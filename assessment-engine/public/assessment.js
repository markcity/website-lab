'use strict';
const app = document.getElementById('app');
const campaign = new URLSearchParams(location.search).get('campaign') || document.querySelector('main').dataset.campaign;
const endpoint = 'campaign.php?' + new URLSearchParams({campaign});
const labels = {
    technology: 'Technology & data', people: 'People & knowledge',
    finance: 'Financial resilience', operations: 'Operations',
    preparedness: 'Preparedness & security'
};
const answers = [];
const details = {first_name: '', email: '', consultant_followup: false, marketing: false};
let assessment, step = -1, key;

function el(tag, text, cls) {
    const node = document.createElement(tag);
    if (text !== undefined) node.textContent = text;
    if (cls) node.className = cls;
    return node;
}
function add(...args) {
    const node = el(...args);
    app.append(node);
    return node;
}
function btn(text, action, cls) {
    const button = add('button', text, cls);
    button.type = 'button';
    button.onclick = action;
    return button;
}
function progress(n) {
    const total = assessment.questions.length;
    add('small', n + ' of ' + total + ' answered');
    const bar = add('progress');
    bar.max = total;
    bar.value = n;
    bar.setAttribute('aria-label', 'Assessment progress');
}
function focusHeading() {
    const title = app.querySelector('h1');
    title.tabIndex = -1;
    title.focus();
    window.scrollTo(0, 0);
}
function go(n) {
    step = n;
    app.replaceChildren();
    if (n < 0) {
        add('small', assessment.title + ' · ' + assessment.questions.length + ' questions');
        add('h1', 'How resilient is your business?');
        add('p', 'Could your business weather a technology failure, an unexpected absence or the loss of a major customer?');
        add('p', 'Get a resilience score and practical steps to prepare for disruptions.');
        add('p', 'Invited by ' + assessment.organisation);
        btn('Start my assessment →', () => go(0), 'primary');
    } else if (n === assessment.questions.length) {
        capture();
    } else {
        const q = assessment.questions[n];
        progress(answers.length);
        add('small', 'Question ' + (n + 1) + ' · ' + (labels[q.category] || q.category));
        add('h1', q.prompt);
        for (const option of q.options) {
            const button = btn(option.label, () => {
                answers[n] = {question_id: q.id, option_id: option.id};
                go(n + 1);
            });
            button.setAttribute('aria-pressed', String(answers[n]?.option_id === option.id));
        }
        btn('← Back', () => go(n - 1), 'back');
    }
    focusHeading();
}
function capture() {
    progress(step);
    add('h1', 'See your results');
    add('p', 'Use fictional details only. The Resilient Future Project saves your name, email, answers, results and permissions in the test database for ' +
        assessment.organisation + ' to test this assessment. Records remain until the test database is cleared. No email will be sent.');
    const form = add('form');
    form.autocomplete = 'off';
    for (const [field, title, type] of [['first_name', 'First name', 'text'], ['email', 'Email address', 'email']]) {
        const label = el('label', title);
        const input = el('input');
        input.type = type;
        input.required = true;
        input.maxLength = type === 'text' ? 100 : 254;
        input.value = details[field];
        if (type === 'text') input.placeholder = 'Alex';
        else input.placeholder = 'alex@example.invalid';
        input.oninput = () => { details[field] = input.value; };
        label.append(input);
        form.append(label);
    }
    for (const [field, title] of [
        ['consultant_followup', 'I agree to follow-up from ' + assessment.organisation + ' about my results.'],
        ['marketing', 'I agree to receive marketing emails from ' + assessment.organisation + '.']
    ]) {
        const label = el('label', undefined, 'choice');
        const input = el('input');
        input.type = 'checkbox';
        input.checked = details[field];
        input.onchange = () => { details[field] = input.checked; };
        label.append(input, document.createTextNode(title + ' (optional)'));
        form.append(label);
    }
    const error = el('p');
    error.setAttribute('role', 'alert');
    const send = el('button', 'View my results', 'primary');
    send.type = 'submit';
    form.append(error, send);
    const back = btn('← Previous question', () => go(step - 1), 'back');
    form.onsubmit = async event => {
        event.preventDefault();
        if (send.disabled) return;
        const inputs = [...form.querySelectorAll('input')];
        Object.keys(details).forEach((field, i) => {
            details[field] = inputs[i].type === 'checkbox' ? inputs[i].checked : inputs[i].value.trim();
        });
        const payload = JSON.stringify({...details, answers, key, revision: assessment.revision});
        const controls = [...inputs, send, back];
        controls.forEach(control => { control.disabled = true; });
        send.textContent = 'Saving…';
        error.textContent = '';
        try {
            const response = await fetch(endpoint, {
                method: 'POST', headers: {'Content-Type': 'application/json'}, body: payload,
                signal: AbortSignal.timeout(15000)
            });
            if (response.ok) {
                results(await response.json());
                return;
            }
            error.textContent = ({
                409: 'This assessment has changed or was already submitted. Reload to start again.',
                422: 'Check your first name, email address and answers.',
                429: 'Too many attempts. Please wait one minute and try again.'
            })[response.status] || 'Unable to confirm submission. Retry with the same details.';
        } catch {
            error.textContent = 'Unable to confirm submission. Retry with the same details.';
        } finally {
            controls.forEach(control => { control.disabled = false; });
            send.textContent = 'View my results';
        }
    };
}
function results(report) {
    app.replaceChildren();
    add('h1', details.first_name + ', your resilience score');
    add('div', report.score === null ? 'Unscored' : report.score + '%', 'score');
    add('p', report.band);
    add('h2', 'Your resilience breakdown');
    for (const [category, score] of Object.entries(report.category_scores)) {
        const row = add('div', undefined, 'category');
        const title = labels[category] || category;
        row.append(el('span', title), el('b', score === null ? 'N/A' : score + '%'));
        if (score !== null) {
            const bar = add('progress');
            bar.max = 100;
            bar.value = score;
            bar.setAttribute('aria-label', title);
        }
    }
    add('h2', 'Priority risks');
    if (!report.priority_risks.length) add('p', 'No priority risks flagged.');
    for (const risk of report.priority_risks) add('p', risk.recommendation, 'flag');
    add('h2', 'Your action plan');
    if (report.recommendations.length) {
        const list = add('ul');
        for (const action of report.recommendations) list.append(el('li', action.recommendation));
    } else {
        add('p', report.priority_risks.length ? 'Start with the priority risks above.' :
            'Maintain and regularly test your existing arrangements.');
    }
    add('p', assessment.disclaimer);
    add('p', 'Saved in the test database. No email has been sent. Leaving this page closes your report.');
    btn('Finish and clear screen', () => location.reload(), 'primary');
    focusHeading();
}
window.addEventListener('pageshow', event => { if (event.persisted) location.reload(); });
async function start() {
    try {
        const response = await fetch(endpoint);
        if (!response.ok) throw new Error();
        assessment = await response.json();
        key = Array.from(crypto.getRandomValues(new Uint8Array(32)), b => b.toString(16).padStart(2, '0')).join('');
        go(-1);
    } catch {
        app.replaceChildren();
        add('h1', 'Assessment unavailable');
        add('p', 'Check the invitation link or try again later.');
        focusHeading();
    }
}
start();
