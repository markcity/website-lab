<?php
$staging = defined('ASSESSMENT_ENV') && ASSESSMENT_ENV === 'staging';
header("Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'");
header('Cache-Control: no-store');
header('Referrer-Policy: no-referrer');
?>
<!doctype html>
<html lang="en-GB">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Assessment | The Resilient Future Project</title>
<link rel="stylesheet" href="<?= $staging ? 'index.php?asset=css' : 'assessment.css' ?>">
<script src="<?= $staging ? 'index.php?asset=js' : 'assessment.js' ?>" defer></script>
<main data-campaign="<?= $staging ? 'staging-demo' : '' ?>">
<header><svg width="44" height="44" viewBox="0 0 44 44" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2">
<circle cx="22" cy="22" r="21"/><path d="M13 34 30 12M18 28Q7 15 31 10Q33 32 18 28Z"/></svg>
The Resilient<br>Future Project</header>
<section id="app"><p>Loading assessment…</p><noscript>Please enable JavaScript to continue.</noscript></section>
<footer><?= $staging ? 'Restricted staging' : 'Development test' ?> · Use fictional details only. Submissions are saved in the test database. Email delivery is inactive.</footer>
</main>
</html>
