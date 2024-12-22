/**
 * Show celebration effects and modal for achievements
 * @param {Object} options
 * @param {string} options.title - Modal title
 * @param {string} options.message - Modal message
 * @param {number} options.points - Points earned (optional)
 * @param {boolean} options.isGameComplete - Whether this is for game completion
 */
export function showWinningCelebration(options = {}) {
    const {
        title = 'Congratulations!',
        message = 'You did it!',
        points = null,
        isGameComplete = false
    } = options;

    // Configure confetti based on achievement type
    const confettiConfig = {
        particleCount: isGameComplete ? 200 : 100,
        spread: isGameComplete ? 90 : 70,
        origin: { y: 0.6 },
        colors: isGameComplete ? ['#FFD700', '#FFA500', '#FF4500'] : undefined
    };
    
    confetti(confettiConfig);
    
    // Support both old and new modal IDs
    const modalId = isGameComplete ? 'gameCompleteModal' : 'categoryCompleteModal';
    const modal = new bootstrap.Modal(document.getElementById(modalId));
    
    // Update modal content if elements exist
    const titleElement = document.querySelector(`#${modalId} .modal-title`);
    const messageElement = document.querySelector(`#${modalId} .modal-body p`);
    const pointsElement = document.getElementById(isGameComplete ? 'finalScore' : 'pointsEarned');
    
    if (titleElement) titleElement.textContent = title;
    if (messageElement) messageElement.textContent = message;
    if (pointsElement && points) pointsElement.textContent = isGameComplete ? 
        formatPoints(points) : 
        `You earned ${formatPoints(points)} points!`;
    
    modal.show();
}

/**
 * Show error message in an alert
 * @param {string} message - Error message to display
 * @param {Object} options - Display options
 */
export function showError(message, options = {}) {
    const {
        type = 'danger',
        duration = 5000,
        container = '.container',
        autoHide = true
    } = options;

    const errorDiv = document.createElement('div');
    errorDiv.className = `alert alert-${type} alert-dismissible fade show`;
    errorDiv.innerHTML = `
        ${escapeHtml(message)}
        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    `;
    
    const containerElement = document.querySelector(container);
    if (containerElement) {
        containerElement.insertBefore(errorDiv, containerElement.firstChild);
    }

    if (autoHide) {
        setTimeout(() => {
            errorDiv.classList.remove('show');
            setTimeout(() => errorDiv.remove(), 150);
        }, duration);
    }
}

/**
 * Escape HTML special characters to prevent XSS
 * @param {string} unsafe - String to escape
 * @returns {string} Escaped string
 */
export function escapeHtml(unsafe) {
    if (typeof unsafe !== 'string') return '';
    return unsafe
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}

/**
 * Format points number with comma separators
 * @param {number} points - Number to format
 * @returns {string} Formatted number
 */
export function formatPoints(points) {
    return points.toString().replace(/\B(?=(\d{3})+(?!\d))/g, ",");
}

/**
 * Copy text to clipboard
 * @param {string} text - Text to copy
 * @returns {Promise<boolean>} Success status
 */
export function copyToClipboard(text) {
    return navigator.clipboard.writeText(text)
        .then(() => true)
        .catch(() => {
            // Fallback for older browsers
            const textarea = document.createElement('textarea');
            textarea.value = text;
            textarea.style.position = 'fixed';
            document.body.appendChild(textarea);
            textarea.select();
            try {
                document.execCommand('copy');
                return true;
            } catch (err) {
                return false;
            } finally {
                document.body.removeChild(textarea);
            }
        });
}

// Maintain backward compatibility
export const showWinningModal = showWinningCelebration;

export function getShareTypeLabel(shareType) {
    return shareType === 'global' ? 'Global' : 'Private';
}

export function getShareTypeIcon(shareType) {
    return shareType === 'global' ? 'fa-globe' : 'fa-lock';
}