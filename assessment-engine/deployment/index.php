<?php
declare(strict_types=1);

// Only the packaged entry point uses the VPS layout. Local PHP tests use a temporary tree.
ini_set('display_errors', '0');
header('Cache-Control: private, no-store');
header('X-Content-Type-Options: nosniff');
header('X-Robots-Tag: noindex, nofollow');
header('Referrer-Policy: no-referrer');

function unavailable(int $status = 503)
{
    http_response_code($status);
    exit('Staging unavailable.');
}

function inside(string $path, string $root): bool
{
    if (DIRECTORY_SEPARATOR === '\\') {
        $path = strtolower($path);
        $root = strtolower($root);
    }
    return strpos($path . DIRECTORY_SEPARATOR, rtrim($root, '/\\') . DIRECTORY_SEPARATOR) === 0;
}

try {
    if (!in_array(strtolower($_SERVER['HTTPS'] ?? ''), ['on', '1'], true)) {
        unavailable(403);
    }
    $web = realpath($_SERVER['DOCUMENT_ROOT'] ?? '');
    if (!$web || empty($_SERVER['DOCUMENT_ROOT'])) {
        unavailable();
    }
    $defaultPrivate = PHP_SAPI === 'cli-server' ? dirname($web) . '/assessment-private' : '/var/www/assessment-private';
    $private = realpath(getenv('ASSESSMENT_PRIVATE_DIR') ?: $defaultPrivate);
    if (!$private || inside($private, $web) || inside($private, __DIR__) || inside($web, $private)) {
        unavailable();
    }
    $file = realpath($private . '/staging.json');
    if (!$file || !inside($file, $private) || !is_readable($file)) {
        unavailable();
    }
    $credentials = $private . '/.htpasswd';
    if (is_link($credentials) || !is_file($credentials) || !is_readable($credentials)
        || !preg_match('~\A([a-zA-Z0-9._-]{1,64}):(\$2y\$12\$[./a-zA-Z0-9]{53})\r?\n?\z~',
            file_get_contents($credentials), $login)) {
        unavailable();
    }
    list(, $user, $hash) = $login;
    // Apache supplies these server variables after authentication, never use HTTP_REMOTE_USER.
    $apacheAuthenticated = strcasecmp($_SERVER['AUTH_TYPE'] ?? '', 'Basic') === 0
        && hash_equals($user, $_SERVER['REMOTE_USER'] ?? '');
    $provided = $_SERVER['PHP_AUTH_USER'] ?? '';
    $password = $_SERVER['PHP_AUTH_PW'] ?? '';
    // Some FastCGI configurations forward only the Authorization header.
    $auth = $_SERVER['HTTP_AUTHORIZATION'] ?? $_SERVER['REDIRECT_HTTP_AUTHORIZATION'] ?? '';
    if ($provided === '' && strncasecmp($auth, 'Basic ', 6) === 0) {
        $pair = base64_decode(substr($auth, 6), true);
        if ($pair !== false && strpos($pair, ':') !== false) {
            list($provided, $password) = explode(':', $pair, 2);
        }
    }
    if (!$apacheAuthenticated && (!hash_equals($user, $provided)
        || $password === '' || !password_verify($password, $hash))) {
        header('WWW-Authenticate: Basic realm="Restricted assessment staging"');
        unavailable(401);
    }
    // Keep the authentication and version check parseable on legacy PHP 7 hosts.
    if (PHP_VERSION_ID < 80300) {
        http_response_code(503);
        header('Content-Type: text/plain; charset=UTF-8');
        exit('FAIL: Assessment Engine requires PHP 8.3 or newer. This web request used PHP ' . PHP_VERSION . '.');
    }
    $settings = json_decode(file_get_contents($file), true, 8, JSON_THROW_ON_ERROR);
    if (($settings['environment'] ?? null) !== 'staging') {
        unavailable();
    }
    define('ASSESSMENT_ENV', 'staging');
    // Some servers dispatch unknown files and PATH_INFO to the directory index.
    $path = parse_url($_SERVER['REQUEST_URI'], PHP_URL_PATH);
    if (!is_string($path) || !preg_match('~/(?:index\.php|assessment\.php|campaign\.php|compatibility\.php)?$~D', $path)) {
        unavailable(404);
    }

    $database = $settings['database'] ?? '';
    if (!is_string($database) || !str_ends_with($database, '.sqlite')
        || !preg_match('~^(?:/|[a-zA-Z]:[\\\\/])~', $database)) {
        unavailable();
    }
    $dir = realpath(dirname($database));
    if (!$dir || inside($dir, $web) || inside($dir, __DIR__) || is_link($database)
        || is_link($dir . '/throttle.sqlite') || strtolower(basename($database)) === 'throttle.sqlite') {
        unavailable();
    }
    define('ASSESSMENT_DATABASE', $dir . DIRECTORY_SEPARATOR . basename($database));
    if (defined('STAGING_ENTRY')) {
        require $private . '/app/' . STAGING_ENTRY;
    } elseif (isset($_GET['asset'])) {
        $asset = $_GET['asset'];
        if (!in_array($asset, ['css', 'js'], true)) {
            unavailable(404);
        }
        header('Content-Type: ' . ($asset === 'js' ? 'text/javascript' : 'text/css') . '; charset=UTF-8');
        readfile($private . '/app/assessment.' . $asset);
    } else {
        require $private . '/app/assessment.php';
    }
} catch (Throwable $error) {
    unavailable();
}
