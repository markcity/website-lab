<?php
// Local PHP development server router to exercise a nested URL without exposing private files.
$path = parse_url($_SERVER['REQUEST_URI'], PHP_URL_PATH);
if (!preg_match('~^/invite/assessment/(assessment\.php|assessment\.css|assessment\.js|campaign\.php)?$~D', $path, $match)) {
    http_response_code(404);
    exit;
}
$file = $match[1] ?? 'assessment.php';
$path = dirname(__DIR__) . '/public/' . $file;
if (str_ends_with($file, '.php')) {
    require $path;
} else {
    header('Content-Type: ' . ($file === 'assessment.js' ? 'text/javascript' : 'text/css'));
    readfile($path);
}
