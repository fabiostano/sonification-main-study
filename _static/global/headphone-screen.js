(() => {
    const trials = [...document.querySelectorAll('[data-headphone-trial]')];
    const field = document.querySelector('input[name="headphone_screen_answers"]');
    const huggins = ['huggins_pitch_answer', 'huggins_pitch_second_answer'].map(
        name => document.querySelector(`input[name="${name}"]`)
    );
    const next = document.getElementById('headphone-screen-next');
    const submit = document.getElementById('headphone-screen-submit');
    if (!trials.length || !field || !next || !submit) return;
    let activeRound = 0;

    function updateControls() {
        const answers = trials.map(trial => trial.querySelector('input:checked')?.value || '');
        const lastRound = activeRound === trials.length - 1;
        const ready = lastRound && answers.every(Boolean);
        field.value = ready ? answers.slice(0, -huggins.length).join('') : '';
        huggins.forEach((input, i) => { input.value = ready ? answers.at(i - huggins.length) : ''; });
        next.hidden = lastRound;
        next.disabled = !answers[activeRound];
        submit.hidden = !lastRound;
        submit.disabled = !ready;
    }

    for (const trial of trials) {
        trial.addEventListener('change', updateControls);
    }
    next.addEventListener('click', () => {
        const previous = trials[activeRound];
        for (const tone of previous.querySelectorAll('audio')) tone.pause();
        previous.hidden = true;
        const current = trials[++activeRound];
        current.hidden = false;
        updateControls();
        current.querySelector('[data-play]').focus();
    });
    field.form.addEventListener('submit', event => {
        if (!field.value) event.preventDefault();
    }, {capture: true});
    window.addEventListener('pageshow', updateControls);
    updateControls();
})();
