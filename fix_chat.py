
import os

def fix_file():
    path = 'static/js/chat.js'
    
    # Read raw bytes
    with open(path, 'rb') as f:
        data = f.read()
        
    # The file has mixed encoding. The first part is UTF-8. The end is likely UTF-16 or just garbled text.
    # We know the valid file ends with:
    #     initVoiceInput();
    # }
    
    # Let's try to decode as UTF-8 ignoring errors to find the cut point
    try:
        text = data.decode('utf-8', errors='ignore')
    except:
        text = str(data)

    # Find the end of the valid code
    marker = "initVoiceInput();"
    idx = text.rfind(marker)
    
    if idx == -1:
        print("Could not find marker!")
        return

    # Find the closing brace after marker
    end_brace_idx = text.find('}', idx)
    
    if end_brace_idx == -1:
        print("Could not find closing brace!")
        return
        
    # Cut off text after the brace
    clean_text = text[:end_brace_idx+1]
    
    # Add the sound logic (manually here to ensure it's clean)
    sound_logic = """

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
        const stored = localStorage.getItem('setting_' + key);
        if (stored === 'true') {
            const toggle = document.getElementById(key + 'Toggle');
            if (toggle) toggle.classList.add('active');
        } else if (stored === 'false') {
             const toggle = document.getElementById(key + 'Toggle');
             if (toggle) toggle.classList.remove('active');
        } else {
             if (key === 'sound') {
                 localStorage.setItem('setting_sound', 'true');
                 const toggle = document.getElementById('soundToggle');
                 if (toggle) toggle.classList.add('active');
             }
        }
    });
}

// Initialize settings when global listener fires
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', loadSettings);
} else {
    loadSettings();
}
"""
    
    new_content = clean_text + sound_logic
    
    with open(path, 'w', encoding='utf-8') as f:
        f.write(new_content)
    
    print("Fixed chat.js successfully!")

if __name__ == "__main__":
    fix_file()
