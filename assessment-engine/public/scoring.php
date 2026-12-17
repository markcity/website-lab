<?php
declare(strict_types=1);
require_once dirname(__DIR__) . '/src/Database.php';
require_once dirname(__DIR__) . '/src/ScoringEngine.php';

function escape(string $text): string
{
    return htmlspecialchars($text, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8');
}

$scenarios = ['mixed' => 'Mixed readiness', 'ready' => 'All ready', 'unknown' => 'All unknown'];
$scenario = $_GET['scenario'] ?? 'mixed';
if (!is_string($scenario) || !isset($scenarios[$scenario])) {
    http_response_code(400);
    exit('Unknown demonstration scenario.');
}
try {
    $engine = new ScoringEngine(Database::connect(), 'business-resilience', 1);
    $mixed = [
        'computer' => 'partial', 'backup' => 'unknown', 'employee' => 'na',
        'cash' => 'unprepared', 'customer' => 'unprepared', 'supplier' => 'na',
        'plan' => 'partial',
    ];
    $answers = [];
    foreach ($engine->questionIds() as $id) {
        $answers[] = [
            'question_id' => $id,
            'option_id' => $scenario === 'mixed' ? ($mixed[$id] ?? 'ready') : $scenario,
        ];
    }
    $result = $engine->score($answers);
} catch (Throwable) {
    http_response_code(503);
    exit('Scoring unavailable. Check PHP compatibility and run python tools/init_db.py.');
}
?>
<!doctype html>
<html lang="en-GB">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Scoring demonstration | Assessment Engine</title>
<style>
body{background:#eef3f1;color:#18352f;font:17px/1.55 system-ui;margin:0}
main{max-width:42rem;margin:auto;padding:1.5rem}
a{color:#12604e}nav{display:flex;gap:.8rem;flex-wrap:wrap}
nav a{padding:.45rem .75rem;border:1px solid;border-radius:.4rem}
[aria-current]{background:#12604e;color:white;text-decoration:none}
section{background:white;padding:1.25rem;margin:1.5rem 0;border-radius:.6rem}
strong{font-size:2rem;display:block}h2{font-size:1.2rem}
label{display:grid;grid-template-columns:8rem 1fr 4rem;align-items:center;text-align:right;gap:.5rem}
progress{width:100%;accent-color:#12604e}summary{cursor:pointer}li{margin:.4rem 0}
</style>
<main>
<a href="./">Assessment Engine</a>
<h1>Business Resilience Check</h1>
<p>Version 1 · Synthetic answers · Nothing is saved or emailed.</p>
<nav aria-label="Scenarios">
<?php foreach ($scenarios as $key => $label): ?>
<a href="?scenario=<?= $key ?>" <?= $key === $scenario ? 'aria-current="page"' : '' ?>><?= escape($label) ?></a>
<?php endforeach ?>
</nav>
<section>
<strong><?= $result['score'] ?>%</strong><?= escape($result['band']) ?>
<h2>Category scores</h2>
<?php foreach ($result['category_scores'] as $category => $score): ?>
<label><?= escape(ucfirst($category)) ?>
<progress max="100" value="<?= $score ?? 0 ?>"></progress>
<?= $score === null ? 'N/A' : "$score%" ?></label>
<?php endforeach ?>
</section>
<?php foreach (['priority_risks' => 'Priority risks', 'recommendations' => 'Other actions'] as $key => $heading): ?>
<h2><?= $heading ?></h2>
<?php if ($result[$key]): ?>
<ul>
<?php foreach ($result[$key] as $action): ?>
<li><?= escape($action['recommendation']) ?></li>
<?php endforeach ?>
</ul>
<?php else: ?>
<p>None for these answers.</p>
<?php endif ?>
<?php endforeach ?>
<details><summary>Review synthetic answers</summary>
<ul>
<?php foreach ($answers as $answer): ?>
<li><?= escape($answer['question_id']) ?> — <?= escape($answer['option_id']) ?></li>
<?php endforeach ?>
</ul></details>
<p>Indicative self-assessment, not an audit or certification.</p>
</main>
</html>
