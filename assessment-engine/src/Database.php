<?php
declare(strict_types=1);

final class Database
{
    public static function connect(): PDO
    {
        return self::open(false);
    }

    public static function forSubmission(): PDO
    {
        return self::open(true);
    }

    private static function open(bool $write): PDO
    {
        $path = dirname(__DIR__) . '/var/development.sqlite';
        if (!is_file($path)) {
            throw new RuntimeException('Development database missing');
        }
        $flags = PHP_VERSION_ID >= 80400
            ? [Pdo\Sqlite::ATTR_OPEN_FLAGS => $write ? Pdo\Sqlite::OPEN_READWRITE : Pdo\Sqlite::OPEN_READONLY]
            : [PDO::SQLITE_ATTR_OPEN_FLAGS => $write ? PDO::SQLITE_OPEN_READWRITE : PDO::SQLITE_OPEN_READONLY];
        $db = new PDO('sqlite:' . $path, null, null, [
            PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
            PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
        ] + $flags);
        $db->exec('PRAGMA busy_timeout = 3000');
        $db->exec('PRAGMA foreign_keys = ON');
        $db->exec('PRAGMA recursive_triggers = ON');
        if ((int) $db->query('PRAGMA user_version')->fetchColumn() !== 1) {
            throw new RuntimeException('Unsupported schema');
        }
        return $db;
    }
}
