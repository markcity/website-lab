<?php
declare(strict_types=1);
header('Content-Type: text/plain; charset=UTF-8');
$checks = [
    'PHP 8.3+ (' . PHP_VERSION . ')' => PHP_VERSION_ID >= 80300,
    'PDO' => extension_loaded('pdo'),
    'PDO SQLite' => extension_loaded('pdo_sqlite'),
    'PHP JSON' => function_exists('json_decode') && function_exists('json_encode'),
    'Private application readable' => is_readable(dirname(__DIR__) . '/src/Database.php')
        && is_readable(dirname(__DIR__) . '/src/Campaign.php')
        && is_readable(dirname(__DIR__) . '/src/ScoringEngine.php'),
    'Private data directory readable and writable' => is_readable(dirname(ASSESSMENT_DATABASE))
        && is_writable(dirname(ASSESSMENT_DATABASE)),
    'Database readable and writable' => is_file(ASSESSMENT_DATABASE)
        && is_readable(ASSESSMENT_DATABASE) && is_writable(ASSESSMENT_DATABASE),
];
try {
    $probe = new PDO('sqlite::memory:');
    $version = $probe->query('SELECT sqlite_version()')->fetchColumn();
    $checks["SQLite 3.37+ ($version)"] = version_compare($version, '3.37.0', '>=');
    $checks['SQLite JSON'] = (bool) $probe->query("SELECT json_valid('[]')")->fetchColumn();
    require_once dirname(__DIR__) . '/src/Database.php';
    $db = Database::forSubmission();
    $checks['Foreign keys'] = (bool) $db->query('PRAGMA foreign_keys')->fetchColumn();
    $checks['Staging campaign'] = (bool) $db->query(
        "SELECT 1 FROM campaigns c JOIN assessment_versions v ON v.id=c.version_id
         WHERE c.slug='staging-demo' AND c.active=1 AND v.published_at IS NOT NULL"
    )->fetchColumn();
    $db->exec('BEGIN IMMEDIATE');
    try {
        $db->exec('CREATE TABLE staging_write_probe (id INTEGER) STRICT');
    } finally {
        $db->exec('ROLLBACK');
    }
    $checks['Staging schema and reversible write'] = true;
} catch (Throwable) {
    $checks['Staging schema and reversible write'] = false;
}
if (in_array(false, $checks, true)) {
    http_response_code(503);
}
foreach ($checks as $label => $pass) {
    echo ($pass ? 'PASS ' : 'FAIL ') . $label . PHP_EOL;
}
