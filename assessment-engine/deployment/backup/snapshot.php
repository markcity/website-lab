<?php
declare(strict_types=1);

// CLI only. Send the checked snapshot to the encryption process, never to a web client.
if (PHP_SAPI !== 'cli' || $argc !== 2) {
    exit(1);
}
ini_set('display_errors', 'stderr');
$source = new SQLite3($argv[1], SQLITE3_OPEN_READONLY);
$source->enableExceptions(true);
$source->busyTimeout(5000);
if ($source->querySingle('PRAGMA application_id') !== 0x41535447) {
    throw new RuntimeException('Expected the staging database');
}
$file = tmpfile();
if (!$file) {
    throw new RuntimeException('Cannot reserve snapshot');
}
$copy = new SQLite3(stream_get_meta_data($file)['uri'], SQLITE3_OPEN_READWRITE);
$copy->enableExceptions(true);
if (!$source->backup($copy) || $copy->querySingle('PRAGMA integrity_check') !== 'ok'
    || $copy->querySingle('SELECT COUNT(*) FROM pragma_foreign_key_check') !== 0) {
    throw new RuntimeException('Snapshot verification failed');
}
$copy->close();
$source->close();
$size = fstat($file)['size'];
if ($size < 512 || stream_copy_to_stream($file, STDOUT) !== $size) {
    throw new RuntimeException('Snapshot transfer failed');
}
fclose($file);
