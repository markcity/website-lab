<?php
declare(strict_types=1);

final class ScoringEngine
{
    private array $questions = [];
    private array $bands;
    private array $categories;

    public function __construct(
        PDO $db,
        private readonly string $templateId,
        private readonly int $version
    ) {
        $query = $db->prepare(
            'SELECT definition FROM assessment_versions
             WHERE template_id = ? AND version = ? AND published_at IS NOT NULL'
        );
        $query->execute([$templateId, $version]);
        $raw = $query->fetchColumn();
        if ($raw === false) {
            throw new OutOfBoundsException('Published assessment not found.');
        }
        $definition = json_decode($raw, true, 512, JSON_THROW_ON_ERROR);
        self::requireDefinition(
            ($definition['id'] ?? null) === $templateId
            && ($definition['version'] ?? null) === $version
            && self::isList($definition['categories'] ?? null)
            && self::isList($definition['questions'] ?? null)
        );
        $this->categories = $definition['categories'];
        $known = [];
        foreach ($this->categories as $category) {
            self::requireDefinition(self::isText($category) && !isset($known[$category]));
            $known[$category] = true;
        }
        $this->loadBands($definition['scoring'] ?? null);
        foreach ($definition['questions'] as $question) {
            $this->loadQuestion($question);
        }
    }

    private static function requireDefinition(bool $valid): void
    {
        if (!$valid) {
            throw new UnexpectedValueException('Invalid or unsupported assessment definition.');
        }
    }

    private static function isList(mixed $value): bool
    {
        return is_array($value) && array_is_list($value) && $value !== [];
    }

    private static function isText(mixed $value): bool
    {
        return is_string($value) && trim($value) !== '';
    }

    private function loadBands(mixed $rules): void
    {
        self::requireDefinition(
            ($rules['method'] ?? null) === 'round(100 * earned / applicable_max)'
            && ($rules['rounding'] ?? null) === 'half_up'
            && ($rules['unknown_score'] ?? null) === 0
            && ($rules['all_not_applicable'] ?? null) === 'unscored'
            && self::isList($rules['bands'] ?? null)
        );
        $next = 0;
        foreach ($rules['bands'] as $band) {
            self::requireDefinition(
                ($band['min'] ?? null) === $next && is_int($band['max'] ?? null)
                && $band['max'] >= $next && $band['max'] <= 100
                && self::isText($band['label'] ?? null)
            );
            $next = $band['max'] + 1;
        }
        self::requireDefinition($next === 101);
        $this->bands = $rules['bands'];
    }

    private function loadQuestion(mixed $q): void
    {
        $id = $q['id'] ?? null;
        $flags = $q['critical_flag_options'] ?? null;
        self::requireDefinition(
            self::isText($id) && !isset($this->questions[$id])
            && in_array($q['category'] ?? null, $this->categories, true)
            && self::isText($q['recommendation'] ?? null)
            && is_array($flags) && array_is_list($flags)
            && self::isList($q['options'] ?? null)
        );
        $options = [];
        foreach ($q['options'] as $option) {
            $key = $option['id'] ?? null;
            self::requireDefinition(
                self::isText($key) && !array_key_exists($key, $options)
                && array_key_exists('points', $option)
            );
            $points = $option['points'];
            self::requireDefinition(match ($key) {
                'na' => $points === null,
                'unknown' => $points === 0,
                default => is_int($points) && $points >= 0 && $points <= 255,
            });
            $options[$key] = $points;
        }
        foreach ($flags as $flag) {
            self::requireDefinition(is_string($flag) && isset($options[$flag]));
        }
        $maximum = max($options);
        self::requireDefinition($maximum > 0);
        $this->questions[$id] = [
            'category' => $q['category'], 'recommendation' => $q['recommendation'],
            'options' => $options, 'maximum' => $maximum, 'flags' => $flags,
        ];
    }

    public function questionIds(): array
    {
        return array_map('strval', array_keys($this->questions));
    }

    private function validate(array $answers): array
    {
        if (!array_is_list($answers)) {
            throw new InvalidArgumentException('Expected a list of answers.');
        }
        $selected = [];
        foreach ($answers as $answer) {
            $id = $answer['question_id'] ?? null;
            $option = $answer['option_id'] ?? null;
            if (!is_array($answer) || count($answer) !== 2 || !is_string($id)
                || !is_string($option) || !isset($this->questions[$id])) {
                throw new InvalidArgumentException('Malformed answer or unexpected question.');
            }
            if (isset($selected[$id])) {
                throw new InvalidArgumentException('Duplicate question.');
            }
            // A listed N/A option has null points, so isset alone would reject it.
            if (!array_key_exists($option, $this->questions[$id]['options'])) {
                throw new InvalidArgumentException('Invalid option for this question.');
            }
            $selected[$id] = $option;
        }
        if (count($selected) !== count($this->questions)) {
            throw new InvalidArgumentException('Missing answers.');
        }
        return $selected;
    }

    private static function percentage(int $earned, int $maximum): ?int
    {
        return $maximum === 0 ? null : (int) round(100 * $earned / $maximum, 0, PHP_ROUND_HALF_UP);
    }

    public function score(array $answers): array
    {
        return $this->evaluate($answers)['result'];
    }

    public function evaluate(array $answers): array
    {
        $selected = $this->validate($answers);
        $rows = [];
        $earned = $maximum = array_fill_keys($this->categories, 0);
        $risks = $actions = [];
        foreach ($this->questions as $id => $question) {
            $option = $selected[$id];
            $points = $question['options'][$option];
            $rows[] = [(string) $id, $option, $points];
            if ($points === null) {
                continue;
            }
            $category = $question['category'];
            $earned[$category] += $points;
            $maximum[$category] += $question['maximum'];
            $action = [
                'question_id' => (string) $id, 'option_id' => $option,
                'recommendation' => $question['recommendation'],
            ];
            if (in_array($option, $question['flags'], true)) {
                $risks[] = $action;
            } elseif ($points < $question['maximum']) {
                $actions[$points][] = $action;
            }
        }
        ksort($actions, SORT_NUMERIC);
        $score = self::percentage(array_sum($earned), array_sum($maximum));
        $categories = [];
        foreach ($this->categories as $category) {
            $categories[$category] = self::percentage($earned[$category], $maximum[$category]);
        }
        $label = 'Unscored';
        foreach ($this->bands as $band) {
            if ($score !== null && $score <= $band['max']) {
                $label = $band['label'];
                break;
            }
        }
        $result = [
            'template_id' => $this->templateId, 'version' => $this->version,
            'score' => $score, 'band' => $label, 'category_scores' => $categories,
            'priority_risks' => $risks, 'recommendations' => array_merge(...$actions),
        ];
        return ['result' => $result, 'answers' => $rows];
    }
}
