
// Sound Notification Logic
function playNotificationSound() {
    // Check if sound is enabled
    if (localStorage.getItem('setting_sound') !== 'true') return;

    try {
        const AudioContext = window.AudioContext || window.webkitAudioContext;
        if (!AudioContext) return;

        const ctx = new AudioContext();
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();

        osc.connect(gain);
        gain.connect(ctx.destination);

        osc.type = 'sine';
        osc.frequency.setValueAtTime(880, ctx.currentTime); // A5
        osc.frequency.exponentialRampToValueAtTime(440, ctx.currentTime + 0.1); // Drop to A4

        gain.gain.setValueAtTime(0.1, ctx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.01, ctx.currentTime + 0.1);

        osc.start();
        osc.stop(ctx.currentTime + 0.1);
    } catch (e) {
        console.error('Audio play error', e);
    }
}

// Settings Toggle Logic
function toggleSetting(key) {
    const current = localStorage.getItem('setting_' + key) === 'true';
    const newValue = !current;
    localStorage.setItem('setting_' + key, newValue);

    // Update UI
    const toggle = document.getElementById(key + 'Toggle');
    if (toggle) {
        if (newValue) toggle.classList.add('active');
        else toggle.classList.remove('active');
    }

    console.log(`Setting ${key} toggled to ${newValue}`);
}

// Initialize Settings
function loadSettings() {
    const settings = ['sound', 'autoScroll', 'enterToSend', 'saveHistory'];
    settings.forEach(key => {
        // Default sound/autoScroll/saveHistory to true if not set? 
        // Let's assume default false except where we want true.
        // Actually, let's check existing UI. UI shows active class for some defaults.
        const stored = localStorage.getItem('setting_' + key);
        if (stored === 'true') {
            const toggle = document.getElementById(key + 'Toggle');
            if (toggle) toggle.classList.add('active');
        } else if (stored === 'false') {
            const toggle = document.getElementById(key + 'Toggle');
            if (toggle) toggle.classList.remove('active');
        } else {
            // Set default for sound to true if not present, to match user expectation "it's not working" implies they expect it.
            if (key === 'sound') {
                localStorage.setItem('setting_sound', 'true');
                const toggle = document.getElementById('soundToggle');
                if (toggle) toggle.classList.add('active');
            }
        }
    });
}
