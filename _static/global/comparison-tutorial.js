(() => {
    const root = document.querySelector('#comparison-tutorial');
    const steps = [...root.querySelectorAll('[data-tutorial-step]')];
    const preview = root.querySelector('[data-tutorial-preview]');
    const estimate = preview.querySelector('.me-value input');
    const slider = preview.querySelector('.me-slider');
    const back = root.querySelector('[data-tutorial-back]');
    const next = root.querySelector('[data-tutorial-next]');
    const submit = root.querySelector('[type=submit]');
    const form = root.closest('form');
    const final = steps.length - 1;
    let active = steps[final].hidden ? 0 : final;

    function updateNext() {
        const target = steps[active].dataset.target;
        next.disabled = Boolean(target && Number(estimate.value) !== Number(target));
    }

    function showStep() {
        steps.forEach((step, index) => { step.hidden = index !== active; });
        preview.hidden = active === final;
        preview.classList.toggle('tutorial-preview-idle', active === 0);
        back.hidden = active === 0;
        next.hidden = active === final;
        submit.hidden = active !== final;
        if (active === final) {
            preview.querySelectorAll('audio').forEach(audio => audio.pause());
        } else {
            estimate.value = '';
            estimate.dispatchEvent(new Event('input'));
            estimate.disabled = slider.disabled = active === 0;
        }
        updateNext();
    }

    preview.addEventListener('input', () => queueMicrotask(updateNext));
    preview.addEventListener('click', () => queueMicrotask(updateNext));
    next.addEventListener('click', () => { active++; showStep(); });
    back.addEventListener('click', () => { active--; showStep(); });
    form.addEventListener('submit', event => {
        if (active === final) return;
        event.preventDefault();
        event.stopImmediatePropagation();
        if (!next.disabled) next.click();
    }, {capture: true});
    showStep();
})();
