<?php
declare(strict_types=1);

final class Campaign
{
    private string $notice;
    private array $row;
    private string $revision;

    public function __construct(private PDO $db, string $slug)
    {
        // Only the public organisation name and published questionnaire leave this boundary.
        $lookup = $db->prepare(
            "SELECT c.id, c.tenant_id, c.version_id, t.name, v.template_id, v.version, v.definition
             FROM campaigns c JOIN tenants t ON t.id=c.tenant_id
             JOIN assessment_versions v ON v.id=c.version_id
             WHERE c.slug=? AND c.active=1 AND v.published_at IS NOT NULL
             AND EXISTS (SELECT 1 FROM tenant_users m JOIN users u ON u.id=m.user_id
                         WHERE m.tenant_id=c.tenant_id AND m.role='owner' AND u.verified_at IS NOT NULL)"
        );
        $lookup->execute([$slug]);
        $row = $lookup->fetch();
        if (!$row) {
            throw new OutOfBoundsException();
        }
        $this->row = $row;
        $this->notice = Database::environment() . '-v1';
        $this->revision = hash('sha256', json_encode([$row, $this->notice], JSON_THROW_ON_ERROR));
    }

    public function questionnaire(): array
    {
        $definition = json_decode($this->row['definition'], true, 512, JSON_THROW_ON_ERROR);
        $questions = [];
        foreach ($definition['questions'] as $q) {
            $questions[] = [
                'id' => $q['id'], 'category' => $q['category'], 'prompt' => $q['prompt'],
                'options' => array_map(static fn($o) => ['id' => $o['id'], 'label' => $o['label']], $q['options']),
            ];
        }
        return [
            'organisation' => $this->row['name'], 'title' => $definition['title'],
            'disclaimer' => $definition['disclaimer'], 'revision' => $this->revision,
            'questions' => $questions,
        ];
    }

    // The caller holds BEGIN IMMEDIATE from campaign lookup through commit.
    public function submit(array $input): array
    {
        $fields = ['first_name','email','consultant_followup','marketing','answers','key','revision'];
        if (count($input) !== count($fields) || array_diff($fields, array_keys($input))
            || !is_string($input['first_name']) || !is_string($input['email'])
            || !is_bool($input['consultant_followup']) || !is_bool($input['marketing'])
            || !is_array($input['answers']) || !is_string($input['key'])
            || !preg_match('/^[0-9a-f]{64}$/D', $input['key'])) {
            throw new InvalidArgumentException();
        }
        if ($input['revision'] !== $this->revision) {
            throw new DomainException();
        }
        $name = trim($input['first_name'], ' ');
        $email = trim($input['email'], ' ');
        if (!preg_match("/^\p{L}[\p{L}\p{M} .’'-]{0,99}$/uD", $name)
            || strlen($email) > 254 || !filter_var($email, FILTER_VALIDATE_EMAIL)) {
            throw new InvalidArgumentException();
        }
        $r = $this->row;
        $engine = new ScoringEngine($this->db, $r['template_id'], $r['version']);
        $evaluation = $engine->evaluate($input['answers']);
        $result = $evaluation['result'];
        $permissions = ['consultant_followup' => $input['consultant_followup'], 'marketing' => $input['marketing']];
        $fingerprint = hash_hmac('sha256', json_encode([
            $this->revision, $name, $email, $permissions, $evaluation['answers'],
        ], JSON_THROW_ON_ERROR), $input['key']);
        $key = hash('sha256', $input['key']);
        $tenant = $r['tenant_id'];
        $check = $this->db->prepare(
            "SELECT json_extract(result,'$.request_digest') FROM submissions
             WHERE tenant_id=? AND campaign_id=? AND idempotency_key=?"
        );
        $check->execute([$tenant, $r['id'], $key]);
        $prior = $check->fetchColumn();
        if ($prior !== false) {
            if (!is_string($prior) || !hash_equals($prior, $fingerprint)) {
                throw new DomainException();
            }
            // Recompute from the supplied answers. Never retrieve a private report by key.
            return $result;
        }
        $this->db->prepare('INSERT INTO respondents(tenant_id,first_name,email) VALUES(?,?,?)')
            ->execute([$tenant, $name, $email]);
        $person = $this->db->lastInsertId();
        $this->db->prepare(
            'INSERT INTO submissions(tenant_id,campaign_id,version_id,respondent_id,idempotency_key,score,result)
             VALUES(?,?,?,?,?,?,?)'
        )->execute([$tenant, $r['id'], $r['version_id'], $person, $key, $result['score'],
                    json_encode($result + ['request_digest' => $fingerprint], JSON_THROW_ON_ERROR)]);
        $submission = $this->db->lastInsertId();
        $answer = $this->db->prepare(
            'INSERT INTO answers(tenant_id,submission_id,question_id,option_id,points) VALUES(?,?,?,?,?)'
        );
        foreach ($evaluation['answers'] as $values) {
            $answer->execute([$tenant, $submission, ...$values]);
        }
        $consent = $this->db->prepare(
            'INSERT INTO consent_events(tenant_id,respondent_id,purpose,granted,notice_version) VALUES(?,?,?,?,?)'
        );
        foreach ($permissions as $purpose => $granted) {
            $consent->execute([$tenant, $person, $purpose, (int) $granted, $this->notice]);
        }
        return $result;
    }
}
