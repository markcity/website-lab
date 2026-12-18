<?php
declare(strict_types=1);
ini_set('display_errors', '0');
header('Content-Type: application/json; charset=UTF-8');
header('Cache-Control: no-store');
header('X-Content-Type-Options: nosniff');
header('Cross-Origin-Resource-Policy: same-origin');
header('Referrer-Policy: no-referrer');
require_once dirname(__DIR__) . '/src/Database.php';
require_once dirname(__DIR__) . '/src/ScoringEngine.php';
require_once dirname(__DIR__) . '/src/Campaign.php';

function reject(int $status): never
{
    http_response_code($status);
    exit('{"error":"Request unavailable"}');
}

function limitRequests(bool $post): void
{
    $db = new PDO('sqlite:' . dirname(Database::path()) . '/throttle.sqlite');
    $db->exec('PRAGMA busy_timeout=2000');
    $db->exec('CREATE TABLE IF NOT EXISTS requests (started INTEGER, client TEXT PRIMARY KEY, hits INTEGER)');
    $window = time();
    $db->prepare('DELETE FROM requests WHERE started <= ?')->execute([$window - 60]);
    $counter = $db->prepare(
        'INSERT INTO requests VALUES(?,?,1) ON CONFLICT(client)
         DO UPDATE SET hits=hits+1 RETURNING hits'
    );
    $counter->execute([$window, hash('sha256', $_SERVER['REMOTE_ADDR'] . ($post ? ':post' : ':get'))]);
    if ($counter->fetchColumn() > ($post ? 20 : 120)) {
        header('Retry-After: 60');
        reject(429);
    }
}

try {
    $method = $_SERVER['REQUEST_METHOD'];
    if (!in_array($method, ['GET', 'POST'], true)) {
        header('Allow: GET, POST');
        reject(405);
    }
    $post = $method === 'POST';
    if (($_SERVER['HTTP_SEC_FETCH_SITE'] ?? 'same-origin') !== 'same-origin') {
        reject(403);
    }
    limitRequests($post);
    $slug = $_GET['campaign'] ?? null;
    if (!is_string($slug) || !preg_match('/^[a-z0-9-]{1,80}$/D', $slug) || count($_GET) !== 1) {
        reject(404);
    }
    if (Database::environment() === 'staging' && $slug !== 'staging-demo') {
        reject(404);
    }
    if ($slug === 'projektor-digital' && (PHP_SAPI !== 'cli-server'
        || !in_array($_SERVER['REMOTE_ADDR'], ['127.0.0.1', '::1'], true))) {
        reject(404);
    }
    if (!$post) {
        $campaign = new Campaign(Database::connect(), $slug);
        echo json_encode($campaign->questionnaire(), JSON_THROW_ON_ERROR);
        exit;
    }
    if (strtolower(trim(explode(';', $_SERVER['CONTENT_TYPE'] ?? '')[0])) !== 'application/json') {
        reject(415);
    }
    if ((int) ($_SERVER['CONTENT_LENGTH'] ?? 0) > 32768) {
        reject(413);
    }
    $raw = file_get_contents('php://input', false, null, 0, 32769);
    if (strlen($raw) > 32768) {
        reject(413);
    }
    $input = json_decode($raw, false, 12, JSON_THROW_ON_ERROR);
    if (!is_object($input) || !is_array($input->answers ?? null)) {
        reject(422);
    }
    foreach ($input->answers as $i => $answer) {
        if (!is_object($answer)) {
            reject(422);
        }
        $input->answers[$i] = (array) $answer;
    }
    $db = Database::forSubmission();
    $db->exec('BEGIN IMMEDIATE');
    try {
        $campaign = new Campaign($db, $slug);
        $response = json_encode($campaign->submit((array) $input), JSON_THROW_ON_ERROR);
        $db->exec('COMMIT');
    } catch (Throwable $e) {
        $db->exec('ROLLBACK');
        throw $e;
    }
    echo $response;
} catch (OutOfBoundsException) {
    reject(404);
} catch (InvalidArgumentException | JsonException) {
    reject(422);
} catch (DomainException) {
    reject(409);
} catch (Throwable) {
    reject(503);
}
