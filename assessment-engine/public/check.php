<?php
header('Content-Type: text/plain; charset=utf-8');
$checks = [
    'PHP 8.3+ (' . PHP_VERSION . ')' => PHP_VERSION_ID >= 80300,
    'PDO' => extension_loaded('pdo'),
    'PDO SQLite' => extension_loaded('pdo_sqlite'),
];
try {
    $db = new PDO('sqlite::memory:');
    $version = $db->query('SELECT sqlite_version()')->fetchColumn();
    $checks["SQLite 3.37+ ($version)"] = version_compare($version, '3.37.0', '>=');
    $db->exec('PRAGMA foreign_keys = ON');
    $checks['Foreign keys'] = (bool) $db->query('PRAGMA foreign_keys')->fetchColumn();
    $checks['SQLite JSON'] = (bool) $db->query("SELECT json_valid('[]')")->fetchColumn();
} catch (Throwable $error) {
    $checks['SQLite feature probe'] = false;
}
$ok = !in_array(false, $checks, true);
if (!$ok) {
    http_response_code(503);
}
foreach ($checks as $label => $passed) {
    echo ($passed ? 'PASS ' : 'FAIL ') . $label . PHP_EOL;
}
exit($ok ? 0 : 1);
