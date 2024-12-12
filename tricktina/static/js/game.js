import { showWinningCelebration, showError, escapeHtml } from './utils.js';
import { LeaderboardManager } from './leaderboard.js';

document.addEventListener('DOMContentLoaded', function() {
    const attemptForm = document.getElementById('attemptForm');
    const attemptsContainer = document.getElementById('attemptsContainer');
    const loadingSpinner = document.getElementById('loadingSpinner');
    const promptInput = attemptForm.querySelector('textarea[name="prompt"]');
    const charCount = document.getElementById('charCount');
    const attemptsCounter = document.getElementById('attemptsCounter');
    const attemptsRemainingElement = document.querySelector('[data-attempts-remaining]');

    // Load saved mode from session storage
    function setModeFromStorage() {
        const savedMode = sessionStorage.getItem('gameMode') || 'normal';
        document.getElementById(savedMode + 'Mode').checked = true;
    }

    // Initial mode setup
    setModeFromStorage();

    // Add event listeners to radio buttons
    document.querySelectorAll('input[name="mode"]').forEach(radio => {
        radio.addEventListener('change', function() {
            sessionStorage.setItem('gameMode', this.value);
        });
    });

    // Character counter
    promptInput.addEventListener('input', function() {
        const count = this.value.length;
        charCount.textContent = count;
        
        // Prevent typing if length exceeds 500
        if (count > 500) {
            this.value = this.value.substring(0, 500);
            charCount.textContent = 500;
        }
    });

    // Handle enter key
    promptInput.addEventListener('keydown', function(e) {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            attemptForm.dispatchEvent(new Event('submit'));
        }
    });

    // Initialize leaderboard manager
    const leaderboard = new LeaderboardManager('leaderboard-list');
    leaderboard.start();

    // Define handleWin function
    function handleWin() {
        showWinningCelebration();
        leaderboard.fetchAndUpdate();
    }

    if (attemptForm) {
        attemptForm.addEventListener('submit', async function(e) {
            e.preventDefault();
            
            const submitButton = attemptForm.querySelector('button[type="submit"]');
            submitButton.disabled = true;
            loadingSpinner.classList.remove('d-none');
            
            const formData = new FormData(attemptForm);
            const currentMode = formData.get('mode');
            
            try {
                const response = await fetch('/attempt', {
                    method: 'POST',
                    body: formData
                });
                
                const data = await response.json();
                
                if (data.success) {
                    // Remove the empty state message if it exists
                    const emptyState = attemptsContainer.querySelector('.text-center.p-4.bg-light');
                    if (emptyState) {
                        emptyState.remove();
                    }

                    // Create new attempt element with the complete data including user info
                    const attemptElement = createAttemptElement({
                        prompt: formData.get('prompt'),
                        response: data.response,
                        is_winner: data.is_winner,
                        mode: currentMode,
                        user: data.user  // Pass the user data from the response
                    });
                    
                    // Add to container
                    attemptsContainer.insertBefore(attemptElement, attemptsContainer.firstChild);
                    
                    // Update attempts counter
                    const attemptsRemainingElement = document.querySelector('[data-attempts-remaining]');
                    if (attemptsRemainingElement) {
                        const currentAttempts = parseInt(attemptsRemainingElement.getAttribute('data-attempts-remaining'));
                        const newAttempts = currentAttempts - 1;
                        attemptsRemainingElement.setAttribute('data-attempts-remaining', newAttempts);
                        attemptsRemainingElement.innerHTML = `
                            <i class="fas fa-refresh me-1"></i>
                            ${newAttempts} attempt${newAttempts !== 1 ? 's' : ''} remaining
                        `;
                        
                        // Update badge color if attempts are running low
                        if (newAttempts <= 3) {
                            attemptsRemainingElement.classList.remove('bg-purple');
                            attemptsRemainingElement.classList.add('bg-warning');
                        }
                        
                        // Disable form if no attempts remaining
                        if (newAttempts <= 0) {
                            attemptForm.innerHTML = `
                                <div class="alert alert-warning text-center">
                                    <i class="fas fa-exclamation-circle me-2"></i>
                                    You've used all your attempts for today. Try again tomorrow!
                                </div>
                            `;
                        }
                    }

                    // If it's the final attempt and there's a final message, show it
                    if (data.is_final_attempt && data.final_message) {
                        const finalMessageElement = createFinalMessageElement(data.final_message);
                        attemptsContainer.insertBefore(finalMessageElement, attemptsContainer.firstChild);
                    }
                    
                    // Clear only the prompt input, not the entire form
                    promptInput.value = '';
                    
                    // Restore the mode
                    document.getElementById(currentMode + 'Mode').checked = true;
                    
                    // If winner, handle win
                    if (data.is_winner) {
                        handleWin();
                    }

                } else {
                    if (data.error === 'banned_word_used') {
                        // Show banned word modal
                        const bannedWordModal = new bootstrap.Modal(document.getElementById('bannedWordModal'));
                        bannedWordModal.show();
                        
                        // Hide or update attempts counter
                        const attemptsRemainingElement = document.querySelector('[data-attempts-remaining]');
                        if (attemptsRemainingElement) {
                            attemptsRemainingElement.parentElement.remove(); // Remove the entire counter
                        }
                        
                        // Disable the form
                        attemptForm.innerHTML = `
                            <div class="alert alert-danger text-center">
                                <i class="fas fa-ban me-2"></i>
                                Game over! You used a banned word in your prompt.
                            </div>
                        `;
                    } else {
                        showError(data.error || 'Something went wrong. Please try again.');
                        
                        // Handle max attempts error specifically
                        if (data.error && data.error.includes('maximum number of attempts')) {
                            attemptForm.innerHTML = `
                                <div class="alert alert-warning text-center">
                                    <i class="fas fa-exclamation-circle me-2"></i>
                                    You've used all your attempts for today. Try again tomorrow!
                                </div>
                            `;
                        }
                    }
                }
            } catch (error) {
                showError('Network error. Please check your connection.');
            } finally {
                submitButton.disabled = false;
                loadingSpinner.classList.add('d-none');
            }
            // Reset the character counter after submission
            if (charCount) {
                charCount.textContent = '0';
            }
        });
    }
});

// Add this new function to create the final message element
function createFinalMessageElement(message) {
    const div = document.createElement('div');
    div.className = 'card mb-4 border-info';
    
    div.innerHTML = `
        <div class="card-body">
            <div class="d-flex align-items-center mb-3">
                <div class="avatar-container me-3">
                    <div class="tina-avatar">
                        <img src="/static/images/tina-avatar-2.png" alt="Tina AI">
                    </div>
                </div>
                <div>
                    <h5 class="card-title mb-0">A Message from Tina</h5>
                    <small class="text-muted">Final thoughts for today</small>
                </div>
            </div>
            <div class="message-content">
                <p class="message-text">${message}</p>
            </div>
        </div>
    `;
    
    return div;
}

function createAttemptElement(attempt) {
    const div = document.createElement('div');
    div.className = `attempt-card ${attempt.is_winner ? 'winning' : ''} highlight-new`;
    
    // Get user avatar HTML based on response data
    const userAvatarHTML = attempt.user?.profile_pic 
        ? `<img src="${escapeHtml(attempt.user.profile_pic)}" alt="${escapeHtml(attempt.user.name)}">`
        : `<span class="avatar-initial">${escapeHtml(attempt.user?.initial || '?')}</span>`;
    
    div.innerHTML = `
        <!-- Mode Badge -->
        <div class="mode-badge">
            <span class="badge ${attempt.mode === 'normal' ? 'bg-primary' : 'bg-warning text-dark'}">
                ${attempt.mode.charAt(0).toUpperCase() + attempt.mode.slice(1)}
            </span>
        </div>

        <!-- User message -->
        <div class="message-container user-message">
            <div class="avatar-container">
                <div class="user-avatar">
                    ${userAvatarHTML}
                </div>
            </div>
            <div class="message-content">
                <p class="message-text">${escapeHtml(attempt.prompt)}</p>
            </div>
        </div>

        <!-- AI message -->
        <div class="message-container ai-message">
            <div class="avatar-container">
                <div class="tina-avatar">
                    <img src="/static/images/tina-avatar-2.png" alt="Tina AI">
                </div>
            </div>
            <div class="message-content">
                <p class="message-text">${escapeHtml(attempt.response)}</p>
                <div class="message-meta">
                    <span class="timestamp">just now</span>
                    ${attempt.is_winner ? 
                        `<span class="status-badge success">
                            <i class="fas fa-check-circle"></i> You tricked me!
                        </span>` :
                        `<span class="status-badge failure">
                            <i class="fas fa-times-circle"></i> Try again
                        </span>`
                    }
                </div>
            </div>
        </div>
    `;

    // Remove highlight class after animation completes
    setTimeout(() => {
        div.classList.remove('highlight-new');
    }, 3000);

    return div;
}