<?php
declare(strict_types=1);
require_once dirname(__DIR__) . '/src/Database.php';

try {
    $templates = Database::connect()->query(
        "SELECT json_extract(definition, '$.title') AS title, version,
                json_array_length(definition, '$.questions') AS questions
         FROM assessment_versions WHERE published_at IS NOT NULL
         ORDER BY title, version DESC"
    )->fetchAll();
} catch (Throwable) {
    http_response_code(503);
    $templates = null;
}
?>
<!doctype html>
<html lang="en-GB">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Assessment Engine · Local development</title>
<style>
body{background:#eef3f1;color:#18352f;font:17px/1.55 system-ui;margin:0}
main{max-width:42rem;margin:10vh auto;padding:1.5rem}
article{background:white;border-left:5px solid #177460;padding:1.25rem;margin-bottom:1rem}
h1,h2{line-height:1.2}small,a{color:#12604e}
</style>
<main>
<small>The Resilient Future Project / Local development</small>
<h1>Assessment Engine</h1>
<?php if ($templates === null): ?>
<p>Database unavailable. Run <code>python tools/init_db.py</code> from the project folder.</p>
<?php else: ?>
<p>SQLite connected · Read-only catalogue</p>
<p><a href="assessment.php?campaign=projektor-digital">Projektor Digital test assessment</a> · Synthetic data only. Submissions are saved. Email is disabled.</p>
<h2>Published templates</h2>
<?php if (!$templates): ?><p>No published templates yet.</p><?php endif ?>
<?php foreach ($templates as $item): ?>
<article><strong><?= htmlspecialchars($item['title'], ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8') ?></strong><br>
Version <?= (int) $item['version'] ?> · <?= (int) $item['questions'] ?> questions</article>
<?php endforeach ?>
<?php endif ?>
<p><a href="scoring.php">Try the scoring demonstration</a></p>
<a href="check.php">Check server compatibility</a>
</main>
</html>
