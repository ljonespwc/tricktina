import { showError, escapeHtml } from './utils.js';
import { LeaderboardManager } from './leaderboard.js';

class GameManager {
    constructor() {
        this.initializeElements();
        this.bindEvents();
        this.currentDifficulty = null;
        this.currentClue = null;
        this.isClueActive = false;  // New state variable
        this.shareModal = new bootstrap.Modal(document.getElementById('shareModal'));
        this.shareTypeInputs = document.querySelectorAll('input[name="shareType"]');
    }

    initializeElements() {
        // Forms and containers
        this.guessForm = document.getElementById('guessForm');
        this.attemptsContainer = document.getElementById('attemptsContainer');
        this.clueContainer = document.getElementById('clueContainer');
        this.clueText = document.getElementById('clueText');
        this.loadingSpinner = document.getElementById('loadingSpinner');
        
        // Buttons and inputs
        this.difficultyButtons = document.querySelectorAll('input[name="difficulty"]');
        this.giveUpButton = document.getElementById('giveUpBtn');
        this.copyLinkButton = document.getElementById('copyLink');
        
        // Modals
        this.categoryCompleteModal = new bootstrap.Modal(document.getElementById('categoryCompleteModal'));
        this.gameCompleteModal = new bootstrap.Modal(document.getElementById('gameCompleteModal'));

        // Initialize game ID and leaderboard
        const gameIdElement = document.querySelector('[data-game-id]');
        if (gameIdElement) {
            this.gameId = gameIdElement.dataset.gameId;  // Set the gameId property
            this.leaderboard = new LeaderboardManager('game-leaderboard', this.gameId);
            this.leaderboard.start();
        } else {
            console.error('Game ID element not found');
        }
    }

    bindEvents() {
        // Category selection
        document.querySelectorAll('.category-card:not(.complete)').forEach(card => {
            card.addEventListener('click', () => this.handleCategorySelect(card));
        });

        // Difficulty selection
        this.difficultyButtons.forEach(button => {
            button.addEventListener('change', () => this.handleDifficultyChange(button.value));
        });

        // Form submission
        if (this.guessForm) {
            this.guessForm.addEventListener('submit', (e) => this.handleGuessSubmit(e));
        }

        // Give up button
        if (this.giveUpButton) {
            this.giveUpButton.addEventListener('click', () => this.handleGiveUp());
        }

        // Share button
        if (this.copyLinkButton) {
            this.copyLinkButton.addEventListener('click', () => this.handleShareLink());
        }
    }

    // Game complete helper method:
    isGameComplete() {
        const totalProgress = document.querySelectorAll('.category-card.complete, .category-card.defeated').length;
        return totalProgress === 5;
    }

    disableGuessForm() {
        const submitButton = this.guessForm.querySelector('button[type="submit"]');
        const guessInput = this.guessForm.querySelector('input[name="guess"]');
        
        submitButton.disabled = true;
        guessInput.disabled = true;
    }

    enableGuessForm() {
        const submitButton = this.guessForm.querySelector('button[type="submit"]');
        const guessInput = this.guessForm.querySelector('input[name="guess"]');
        
        submitButton.disabled = false;
        guessInput.disabled = false;
    }

    async handleCategorySelect(card) {
        if (this.isGameComplete()) {
            return; // Prevent category selection if game is complete
        }

        // Check if category is completed or defeated
        if (card.classList.contains('complete') || card.classList.contains('defeated')) {
            return; // Exit early if category is completed or defeated
        }
        
        if (!this.gameId) {
            console.error('Game ID not found');
            showError('Error loading category');
            return;
        }

        // Reset all states for new category
        this.currentDifficulty = null;
        this.currentClue = null;
        this.isClueActive = false;
        this.clearDifficultySelection();
        this.unlockDifficultyControls();

        // Remove active class from all cards
        document.querySelectorAll('.category-card').forEach(c => 
            c.classList.remove('active'));
        
        // Add active class to selected card
        card.classList.add('active');
        
        const categoryId = card.dataset.categoryId;
        
        // Show the game form section
        const gameFormSection = document.querySelector('.game-form-section');
        if (gameFormSection) {
            gameFormSection.classList.remove('d-none');
            
            // Update the category name
            const categoryName = card.querySelector('.h5').textContent;
            document.getElementById('activeCategoryName').textContent = categoryName;
        }

        // Reset and update form
        if (this.guessForm) {
            this.guessForm.reset();
            const categoryInput = this.guessForm.querySelector('[name="category_id"]');
            if (categoryInput) {
                categoryInput.value = categoryId;
            }
            this.disableGuessForm();  // Disable form when selecting new category
        }
        
        // Hide any previous clue
        if (this.clueContainer) {
            this.clueContainer.classList.add('d-none');
        }

        // Clear any previous attempts display
        if (this.attemptsContainer) {
            this.attemptsContainer.innerHTML = '';
        }

        // Load previous attempts for this category
        try {
            console.log(`Fetching attempts for game ${this.gameId}, category ${categoryId}`);
            const response = await fetch(`/game/${this.gameId}/category/${categoryId}`);
            if (!response.ok) {
                const errorText = await response.text();
                console.error('Server response:', errorText);
                throw new Error(`HTTP error! status: ${response.status}`);
            }
            const data = await response.json();
            console.log('Category data:', data);
            
            if (data.success && data.category && Array.isArray(data.category.attempts)) {
                this.displayPreviousAttempts(data.category.attempts);
            } else {
                console.error('Invalid response format:', data);
                throw new Error('Invalid response format');
            }
        } catch (error) {
            console.error('Error loading category attempts:', error);
            showError('Failed to load category attempts');
        }
    }

    async handleDifficultyChange(difficulty) {
        if (this.isClueActive) {
            return;
        }

        // Show spinner on selected difficulty button
        const selectedBtn = document.querySelector(`label[for="difficulty${difficulty.charAt(0).toUpperCase() + difficulty.slice(1)}"]`);
        const spinner = selectedBtn.querySelector('.spinner-border');
        const textSpan = selectedBtn.querySelector('.difficulty-text');
        
        spinner.classList.remove('d-none');
        textSpan.classList.add('opacity-0');  // Hide text while loading

        this.currentDifficulty = difficulty;
        const categoryId = this.guessForm.querySelector('[name="category_id"]').value;

        try {
            const response = await fetch('/game/clue', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    category_id: categoryId,
                    difficulty: difficulty
                })
            });

            const data = await response.json();
            if (data.success) {
                this.currentClue = data.clue;
                this.clueText.textContent = data.clue;
                this.clueContainer.classList.remove('d-none');
                this.isClueActive = true;
                this.lockDifficultyControls();
                this.enableGuessForm();  // Enable form after getting clue
            } else {
                showError(data.error);
                this.clearDifficultySelection();
            }
        } catch (error) {
            showError('Failed to get clue. Please try again.');
            this.clearDifficultySelection();
        } finally {
            // Hide spinner and restore text
            spinner.classList.add('d-none');
            textSpan.classList.remove('opacity-0');
        }
    }

    async handleGuessSubmit(e) {
        e.preventDefault();
        if (!this.currentDifficulty || !this.currentClue) {
            showError('Please select a difficulty level first');
            return;
        }

        const formData = new FormData(this.guessForm);
        formData.append('difficulty', this.currentDifficulty);
        formData.append('clue', this.currentClue);

        try {
            const response = await fetch('/game/attempt', {
                method: 'POST',
                body: formData
            });

            const data = await response.json();
            if (data.success) {
                this.handleAttemptSuccess(data);
                this.unlockDifficultyControls();  // Unlock controls after attempt
                this.isClueActive = false;  // Reset clue active state
            } else {
                showError(data.error);
            }
        } catch (error) {
            showError('Network error. Please try again.');
        }
    }

    handleAttemptSuccess(data) {
        const attemptElement = this.createAttemptElement({
            guess: data.guess || this.guessForm.querySelector('[name="guess"]').value,
            difficulty: this.currentDifficulty,
            is_correct: data.is_correct,
            points: data.points,
            created_at: new Date().toISOString()
        });
        
        if (this.attemptsContainer) {
            const noAttemptsMsg = this.attemptsContainer.querySelector('.text-center');
            if (noAttemptsMsg) {
                noAttemptsMsg.remove();
            }
            this.attemptsContainer.insertBefore(attemptElement, this.attemptsContainer.firstChild);
        }

        // Clear form and reset states
        this.guessForm.reset();
        this.currentDifficulty = null;
        this.currentClue = null;
        this.isClueActive = false;  // Reset clue active state
        this.clueContainer.classList.add('d-none');
        this.clearDifficultySelection();  // New method to clear selection
        this.disableGuessForm();  // Add this line to disable form after any attempt

        if (data.is_correct) {
            this.handleCorrectGuess(data);
        } else if (data.max_attempts_reached) {
            this.handleMaxAttemptsReached(data);
        }
    }

    // New helper methods
    lockDifficultyControls() {
        this.difficultyButtons.forEach(btn => {
            btn.disabled = true;
            btn.parentElement.classList.add('disabled');
        });
    }

    unlockDifficultyControls() {
        this.difficultyButtons.forEach(btn => {
            btn.disabled = false;
            btn.parentElement.classList.remove('disabled');
        });
    }

    clearDifficultySelection() {
        this.difficultyButtons.forEach(btn => {
            btn.checked = false;
            btn.parentElement.classList.remove('active');
            // Reset any spinners that might be visible
            const spinner = btn.parentElement.querySelector('.spinner-border');
            const textSpan = btn.parentElement.querySelector('.difficulty-text');
            if (spinner) {
                spinner.classList.add('d-none');
            }
            if (textSpan) {
                textSpan.classList.remove('opacity-0');
            }
        });
    }

    updateTotalProgress() {
        const completedCount = document.querySelectorAll('.category-card.complete').length;
        const defeatedCount = document.querySelectorAll('.category-card.defeated').length;
        const totalProgress = completedCount + defeatedCount;
        
        const progressBar = document.querySelector('.progress-bar');
        const progressText = document.querySelector('.progress + p strong');
        
        if (progressBar && progressText) {
            const percentage = (totalProgress / 5) * 100;
            progressBar.style.width = `${percentage}%`;
            progressText.textContent = `${totalProgress}/5`;
        }
    }

    handleMaxAttemptsReached(data) {
        console.log('Max attempts reached:', data);  // Debug log
        
        // Update category card first
        const categoryCard = document.querySelector(`[data-category-id="${data.category_id}"]`);
        if (categoryCard) {
            categoryCard.classList.remove('active');
            categoryCard.classList.add('defeated');
            
            const badgeHtml = `
                <span class="badge bg-danger">
                    <i class="fas fa-times me-1"></i>Defeated
                </span>
            `;
            categoryCard.querySelector('.card-body > div').insertAdjacentHTML('beforeend', badgeHtml);
        }

        // Hide the game form section
        const gameFormSection = document.querySelector('.game-form-section');
        if (gameFormSection) {
            gameFormSection.classList.add('d-none');
        }

        // Update progress
        this.updateTotalProgress();

        // Show defeat modal
        document.getElementById('correctAnswer').textContent = data.answer;
        const modal = new bootstrap.Modal(document.getElementById('categoryDefeatModal'));
        modal.show();
        
        // Don't reload the page, just close the modal
        document.getElementById('categoryDefeatModal').addEventListener('hidden.bs.modal', () => {
            // Optional: Check if game is complete after defeat
            const totalProgress = document.querySelectorAll('.category-card.complete, .category-card.defeated').length;
            if (totalProgress === 5) {
                location.reload();  // Only reload if game is complete
            }
        }, { once: true });
    }

    handleCorrectGuess(data) {
        console.log('Handling correct guess:', data);

        // Update UI for the completed category
        const categoryCard = document.querySelector(`[data-category-id="${data.category_id}"]`);
        if (categoryCard) {
            categoryCard.classList.add('complete');
            categoryCard.classList.remove('active');
            
            // Add complete badge
            const badgeContainer = categoryCard.querySelector('.d-flex');
            if (badgeContainer) {
                const badge = document.createElement('span');
                badge.className = 'badge bg-success';
                badge.innerHTML = '<i class="fas fa-check me-1"></i>Complete';
                badgeContainer.appendChild(badge);
            }
            // Add category stats
            if (data.points !== undefined) {
                const cardBody = categoryCard.querySelector('.card-body');
                const statsHtml = `
                    <div class="mt-2 small text-muted">
                        <div>Points: ${data.points}</div>
                        <div>Attempts: ${data.attempts}</div>
                        <div>Avg difficulty: ${data.avg_difficulty?.toFixed(1) || '0.0'}</div>
                    </div>
                `;
                cardBody.insertAdjacentHTML('beforeend', statsHtml);
            } else {
                console.warn('Missing stats data:', data);
            }
        }

        // Hide the game form section
        const gameFormSection = document.querySelector('.game-form-section');
        if (gameFormSection) {
            gameFormSection.classList.add('d-none');
        }

        // Update progress bar and count
        this.updateTotalProgress();

        // Update total points in header
        const pointsBadge = document.querySelector('.header-gradient .badge.bg-light.text-dark');
        if (pointsBadge) {
            pointsBadge.innerHTML = `<i class="fas fa-trophy me-1"></i>${data.total_points} points`;
        }

        // Check if game is complete
        const completedCount = document.querySelectorAll('.category-card.complete').length;
        const defeatedCount = document.querySelectorAll('.category-card.defeated').length;
        const isGameComplete = (completedCount + defeatedCount) === 5;

        console.log('Game completion check:', {
            completedCount,
            defeatedCount,
            isGameComplete,
            dataGameCompleted: data.game_completed
        });

        if (isGameComplete || data.game_completed) {
            // Show completion modal with final score
            document.getElementById('finalScore').textContent = data.total_points;
            this.gameCompleteModal.show();

            // Trigger confetti
            confetti({
                particleCount: 100,
                spread: 70,
                origin: { y: 0.6 }
            });

            // Add Complete Game button if not already present
            const existingButton = document.querySelector('.complete-game-button');
            if (!existingButton) {
                const gameContainer = document.querySelector('.categories-grid');
                if (gameContainer) {
                    const buttonContainer = document.createElement('div');
                    buttonContainer.className = 'text-center mt-4';
                    buttonContainer.innerHTML = `
                        <form action="/game/${this.gameId}/complete" method="POST" class="d-inline">
                            <button type="submit" class="btn btn-purple complete-game-button">
                                <i class="fas fa-flag-checkered me-2"></i>Complete Game
                            </button>
                        </form>
                    `;
                    gameContainer.after(buttonContainer);
                }
            }
        } else {
            // Show category completion modal
            document.getElementById('pointsEarned').textContent = 
                `You earned ${data.points} points!`;
            this.categoryCompleteModal.show();
        }
    }

    async handleGiveUp() {
        if (!confirm('Are you sure you want to give up on this category? You won\'t earn any points.')) {
            return;
        }

        const categoryId = this.guessForm.querySelector('[name="category_id"]').value;
        const sessionId = this.guessForm.querySelector('[name="session_id"]').value;

        console.log('Starting give up process:', { categoryId, sessionId });

        try {
            const response = await fetch('/game/give-up', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ category_id: categoryId, session_id: sessionId })
            });

            const data = await response.json();
            console.log('Give up response:', data);

            if (data.success) {
                console.log('Give up successful, updating UI...');
                
                // Reset states
                this.currentDifficulty = null;
                this.currentClue = null;
                this.isClueActive = false;
                this.clearDifficultySelection();

                // Update UI for the category
                const categoryCard = document.querySelector(`[data-category-id="${data.category_id}"]`);
                console.log('Found category card:', categoryCard);
                
                if (categoryCard) {
                    categoryCard.classList.remove('active');
                    categoryCard.classList.add('defeated');
                    
                    // Update the badge
                    const badgeHtml = `
                        <span class="badge bg-danger">
                            <i class="fas fa-times me-1"></i>Defeated
                        </span>
                    `;
                    categoryCard.querySelector('.card-body > div').insertAdjacentHTML('beforeend', badgeHtml);
                }

                // Log current progress state before update
                const beforeComplete = document.querySelectorAll('.category-card.complete').length;
                const beforeDefeated = document.querySelectorAll('.category-card.defeated').length;
                console.log('Progress before update:', { 
                    complete: beforeComplete, 
                    defeated: beforeDefeated, 
                    total: beforeComplete + beforeDefeated 
                });

                // Update progress
                this.updateTotalProgress();

                // Log progress state after update
                const afterComplete = document.querySelectorAll('.category-card.complete').length;
                const afterDefeated = document.querySelectorAll('.category-card.defeated').length;
                console.log('Progress after update:', { 
                    complete: afterComplete, 
                    defeated: afterDefeated, 
                    total: afterComplete + afterDefeated 
                });

                // Reset game form section
                const gameFormSection = document.querySelector('.game-form-section');
                if (gameFormSection) {
                    gameFormSection.classList.add('d-none');
                }

                // Check total progress
                const totalProgress = afterComplete + afterDefeated;
                console.log('Final total progress:', totalProgress);

                // If all categories are now complete/defeated, refresh to show game complete
                if (totalProgress === 5) {
                    console.log('All categories completed/defeated, refreshing page...');
                    location.reload();
                }
            } else {
                console.error('Give up failed:', data.error);
                showError(data.error);
            }
        } catch (error) {
            console.error('Give up error:', error);
            showError('Failed to process give up request.');
        }
    }

    async handleShareLink() {
        const shareLink = document.getElementById('shareLink');
        const shareType = document.querySelector('input[name="shareType"]:checked').value;
        
        try {
            // First, update share settings
            const response = await fetch(`/game/${this.gameId}/share`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ share_type: shareType })
            });

            const data = await response.json();
            if (!data.success) {
                throw new Error(data.error || 'Failed to update share settings');
            }

            // Update share link with share code
            const shareUrl = new URL(window.location.origin);
            shareUrl.pathname = `/game/shared/${data.share_code}`;
            shareLink.value = shareUrl.toString();

            // Copy to clipboard
            await navigator.clipboard.writeText(shareLink.value);
            this.copyLinkButton.innerHTML = '<i class="fas fa-check"></i>';
            setTimeout(() => {
                this.copyLinkButton.innerHTML = '<i class="fas fa-copy"></i>';
            }, 2000);

        } catch (err) {
            showError('Failed to share game: ' + err.message);
        }
    }

    createAttemptElement(attempt) {
        console.log('Creating attempt element with:', attempt);
        
        const div = document.createElement('div');
        div.className = `attempt-card mb-2 ${attempt.is_correct ? 'bg-success-subtle' : 'wrong'}`;
        
        const timeDisplay = attempt.formatted_time || 'just now';
        
        div.innerHTML = `
            <div class="d-flex justify-content-between align-items-center">
                <div>
                    <p class="mb-1"><strong>Guess:</strong> ${escapeHtml(attempt.guess)}</p>
                    <p class="mb-0 small">
                        <span class="badge ${this.getDifficultyClass(attempt.difficulty)} me-2">
                            Level ${attempt.difficulty}
                        </span>
                        ${timeDisplay}
                        ${!attempt.is_correct ? '<span class="try-again-label ms-2">Sorry, try again!</span>' : ''}
                    </p>
                </div>
                ${attempt.is_correct ? `
                    <div class="text-success">
                        <i class="fas fa-check-circle me-1"></i>
                        +${attempt.points} points
                    </div>
                ` : ''}
            </div>
        `;

        return div;
    }

    displayPreviousAttempts(attempts) {
        if (!this.attemptsContainer) return;

        // Clear existing attempts
        this.attemptsContainer.innerHTML = '';

        if (!attempts || attempts.length === 0) {
            this.attemptsContainer.innerHTML = `
                <div class="text-center text-muted p-4">
                    <i class="fas fa-history mb-2 fs-3"></i>
                    <p class="mb-0">No attempts yet for this category</p>
                </div>
            `;
            return;
        }

        // Sort attempts by created_at in descending order (most recent first)
        const sortedAttempts = [...attempts].sort((a, b) => {
            return new Date(b.created_at) - new Date(a.created_at);
        });

        // Create and add attempt elements
        sortedAttempts.forEach(attempt => {
            const attemptElement = this.createAttemptElement(attempt);
            this.attemptsContainer.appendChild(attemptElement);
        });
    }

    getDifficultyClass(difficulty) {
        const difficultyNum = parseInt(difficulty);
        if (difficultyNum <= 3) return 'bg-success';
        if (difficultyNum <= 7) return 'bg-warning';
        return 'bg-danger';
    }
}

// Initialize game when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    new GameManager();
});