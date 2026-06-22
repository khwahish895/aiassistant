
// Incognito Mode Functions
let incognitoMode = false;

async function loadIncognitoStatus() {
    try {
        const response = await fetch('/incognito-status');
        if (response.ok) {
            const data = await response.json();
            incognitoMode = data.incognito;
            updateIncognitoUI(incognitoMode);
        }
    } catch (error) {
        console.error('Error loading incognito status:', error);
    }
}

function toggleIncognito() {
    const modal = document.getElementById('incognitoModal');
    const hasSeenWarning = localStorage.getItem('incognitoWarningShown');

    if (incognitoMode) {
        // If already in incognito, turn it off directly
        confirmIncognito();
    } else {
        // Show warning modal only if user hasn't seen it before
        if (!hasSeenWarning) {
            modal.classList.add('active');
        } else {
            // Directly enable if warning was already shown
            confirmIncognito();
        }
    }
}

async function confirmIncognito() {
    try {
        const response = await fetch('/toggle-incognito', { method: 'POST' });
        if (response.ok) {
            const data = await response.json();
            incognitoMode = data.incognito;
            updateIncognitoUI(incognitoMode);
            closeIncognitoModal();

            // Mark warning as shown
            if (incognitoMode) {
                localStorage.setItem('incognitoWarningShown', 'true');
            }

            // Show centered toast notification
            if (incognitoMode) {
                showToast('🕶️ Incognito Mode Enabled', 'Your messages will not be saved');
            } else {
                showToast('✅ Incognito Mode Disabled', 'Your messages will now be saved normally');
            }
        }
    } catch (error) {
        console.error('Error toggling incognito:', error);
    }
}

function showToast(title, message) {
    // Create toast element
    const toast = document.createElement('div');
    toast.className = 'incognito-toast';
    toast.innerHTML = `
        <div class="toast-title">${title}</div>
        <div class="toast-message">${message}</div>
    `;

    document.body.appendChild(toast);

    // Trigger animation
    setTimeout(() => toast.classList.add('show'), 10);

    // Remove after 1.5 seconds
    setTimeout(() => {
        toast.classList.remove('show');
        setTimeout(() => toast.remove(), 300);
    }, 1500);
}

function closeIncognitoModal() {
    const modal = document.getElementById('incognitoModal');
    modal.classList.remove('active');
}

function updateIncognitoUI(isIncognito) {
    const btn = document.getElementById('incognitoBtn');

    if (isIncognito) {
        btn.classList.add('active');
    } else {
        btn.classList.remove('active');
    }
}

// Load incognito status on page load
window.addEventListener('DOMContentLoaded', () => {
    loadIncognitoStatus();
});
