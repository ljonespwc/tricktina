import { showError, escapeHtml } from './utils.js';
import { LeaderboardManager } from './leaderboard.js';

class GameManager {
    constructor() {
        console.log('GameManager constructor starting...');
        this.initializeElements();
        console.log('After initialization - Progress ID:', this.progressId);
        this.bindEvents();
        this.currentCategory = null;
        this.answerChoices = null;
        this.attemptCount = 0;
        this.remainingPoints = 100;
        this.maxAttempts = 3;
        this.attemptsRemainingElement = document.getElementById('attemptsRemaining');
        this.difficultyDeductions = {
            'easy': 10,
            'medium': 20,
            'hard': 30
        };

        this.challengeId = null;
        this.progressId = null;
        this.currentDifficulty = null;
        this.correctCategories = 0;

        // Get current difficulty from DOM if not set during initialization
        if (!this.currentDifficulty) {
            const container = document.querySelector('.container[data-game-id]');
            this.currentDifficulty = container?.dataset.difficulty || 'easy';
            console.log('Current difficulty set from DOM:', this.currentDifficulty);
        }

        // Check for stored advancement state after initialization
        this.checkStoredAdvancement();
    }

    initializeElements() {
        console.log('Initializing elements...');
        
        // Get container with game data - update selector to match actual HTML
        const container = document.querySelector('.container[data-game-id]');
        console.log('Found container:', container);
        
        if (container) {
            // Store all data attributes as properties
            this.gameId = container.dataset.gameId;
            this.challengeId = container.dataset.challengeId;
            this.progressId = container.dataset.progressId;
            this.currentDifficulty = container.dataset.difficulty;
            this.correctCategories = parseInt(container.dataset.correctCategories) || 0;
            
            // Store in session storage as backup
            sessionStorage.setItem('gameProgressId', this.progressId);
            sessionStorage.setItem('gameDifficulty', this.currentDifficulty);
            
            console.log('Initialized game data:', {
                gameId: this.gameId,
                challengeId: this.challengeId,
                progressId: this.progressId,
                difficulty: this.currentDifficulty,
                correctCategories: this.correctCategories
            });
        } else {
            // Try to recover from session storage
            this.progressId = sessionStorage.getItem('gameProgressId');
            this.currentDifficulty = sessionStorage.getItem('gameDifficulty');
            console.error('Game container not found, recovered data:', {
                progressId: this.progressId,
                difficulty: this.currentDifficulty
            });
        }

        // Add advancement button container
        this.advancementContainer = document.createElement('div');
        this.advancementContainer.className = 'text-center mt-4';
        const categoriesGrid = document.querySelector('.categories-grid');
        if (categoriesGrid) {
            categoriesGrid.after(this.advancementContainer);
        } else {
            console.error('Categories grid not found!');
        }
        
        // Core elements
        this.answerChoicesContainer = document.getElementById('answerChoicesContainer');
        this.attemptsContainer = document.getElementById('attemptsContainer');
        this.activeCategoryName = document.getElementById('activeCategoryName');
        this.updateTotalProgress();
        
        // Buttons and inputs
        this.copyLinkButton = document.getElementById('copyLink');
        
        // Modals
        this.categoryCompleteModal = new bootstrap.Modal(document.getElementById('categoryCompleteModal'));
        this.gameCompleteModal = new bootstrap.Modal(document.getElementById('gameCompleteModal'));

        // Get game ID and initialize leaderboard
        const gameIdElement = document.querySelector('[data-game-id]');
        if (gameIdElement) {
            this.gameId = gameIdElement.dataset.gameId;
            this.leaderboard = new LeaderboardManager('game-leaderboard', this.gameId);
            this.leaderboard.start();
        }

        // Share-related elements
        this.shareUrlInput = document.getElementById('shareUrl');
        this.copyShareButton = document.getElementById('copyShareLink');
        this.publishGloballyBtn = document.getElementById('publishGloballyBtn');
        this.shareCount = document.getElementById('shareCount');

        // Initialize tooltips
        this.initializeTooltips();
    }

    checkStoredAdvancement() {
        console.log('Checking stored advancement...');
        
        // Only proceed if we have a progress ID
        if (!this.progressId) {
            console.log('No progress ID available');
            return;
        }

        const storageKey = `challenge_${this.progressId}`;
        const canAdvance = localStorage.getItem(`${storageKey}_can_advance`);
        const nextDifficulty = localStorage.getItem(`${storageKey}_next_difficulty`);
        const completedCategories = localStorage.getItem(`${storageKey}_completed_categories`);

        console.log('Stored advancement state:', {
            canAdvance,
            nextDifficulty,
            completedCategories,
            currentDifficulty: this.currentDifficulty
        });

        // If we have stored state
        if (canAdvance === 'true' && nextDifficulty && completedCategories) {
            this.correctCategories = parseInt(completedCategories);
            
            // Determine if we should show advancement button
            const validProgression = 
                (this.currentDifficulty === 'easy' && nextDifficulty === 'medium') ||
                (this.currentDifficulty === 'medium' && nextDifficulty === 'hard');

            if (validProgression) {
                console.log('Showing advancement button for:', nextDifficulty);
                this.showAdvancementButton(nextDifficulty);
            } else {
                console.log('Invalid progression path');
            }
        }
    }

    clearStoredAdvancement() {
        if (this.progressId) {
            const storageKey = `challenge_${this.progressId}`;
            localStorage.removeItem(`${storageKey}_can_advance`);
            localStorage.removeItem(`${storageKey}_next_difficulty`);
            localStorage.removeItem(`${storageKey}_completed_categories`);
        }
    }

    showAdvancementButton(nextDifficultyParam = null) {
        // Determine next difficulty based on current if not provided
        const nextDifficulty = nextDifficultyParam || 
            (this.currentDifficulty === 'easy' ? 'medium' : 
            this.currentDifficulty === 'medium' ? 'hard' : null);
        
        if (!nextDifficulty) {
            console.error('Could not determine next difficulty level');
            return;
        }

        const buttonHtml = `
            <button class="btn btn-lg btn-purple advancement-button">
                <i class="fas fa-arrow-right me-2"></i>
                Continue to ${nextDifficulty.charAt(0).toUpperCase() + nextDifficulty.slice(1)} Difficulty
            </button>
        `;
        
        this.advancementContainer.innerHTML = buttonHtml;
        
        // Add click handler
        const advancementButton = this.advancementContainer.querySelector('.advancement-button');
        if (advancementButton) {
            advancementButton.addEventListener('click', () => this.handleAdvancement(nextDifficulty));
        }

        // Store advancement state
        if (this.progressId) {
            const storageKey = `challenge_${this.progressId}`;
            localStorage.setItem(`${storageKey}_can_advance`, 'true');
            localStorage.setItem(`${storageKey}_next_difficulty`, nextDifficulty);
            localStorage.setItem(`${storageKey}_completed_categories`, this.correctCategories.toString());
        }
    }

    bindEvents() {
        // Category selection
        document.querySelectorAll('.category-card').forEach(card => {
            card.addEventListener('click', () => this.handleCategorySelect(card));
        });

        // Bind share-related events
        if (this.copyShareButton) {
            this.copyShareButton.addEventListener('click', () => this.handleCopyShare());
        }
        
        if (this.publishGloballyBtn) {
            this.publishGloballyBtn.addEventListener('click', () => this.handlePublishGlobally());
        }
    }

    initializeTooltips() {
        // Initialize all tooltips
        const tooltips = document.querySelectorAll('[data-bs-toggle="tooltip"]');
        tooltips.forEach(tooltip => {
            new bootstrap.Tooltip(tooltip);
        });
    }

    // Game complete helper method:
    isGameComplete() {
        const totalProgress = document.querySelectorAll('.category-card.complete, .category-card.defeated').length;
        return totalProgress === 5;
    }

    async handleCopyShare() {
            if (!this.shareUrlInput) return;

            try {
                const shareUrl = this.shareUrlInput.value;
                await navigator.clipboard.writeText(shareUrl);
                
                // Visual feedback
                const button = this.copyShareButton;
                const originalContent = button.innerHTML;
                button.classList.add('btn-copy-success');
                button.innerHTML = '<i class="fas fa-check"></i>';
                
                // Small confetti
                confetti({
                    particleCount: 30,
                    spread: 40,
                    origin: { y: 0.5 },
                    zIndex: 2000
                });

                // Reset button after 2 seconds
                setTimeout(() => {
                    button.classList.remove('btn-copy-success');
                    button.innerHTML = originalContent;
                }, 2000);

                // Update tooltip
                const tooltip = bootstrap.Tooltip.getInstance(button);
                if (tooltip) {
                    tooltip.setContent({ '.tooltip-inner': 'Copied!' });
                    setTimeout(() => {
                        tooltip.setContent({ '.tooltip-inner': 'Copy to clipboard' });
                    }, 2000);
                }

            } catch (err) {
                console.error('Failed to copy:', err);
                showError('Failed to copy share link');
            }
        }

    async handlePublishGlobally() {
        try {
            const response = await fetch(`/game/${this.gameId}/publish`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                }
            });

            const data = await response.json();

            if (data.success) {
                // Hide modal
                const publishModal = bootstrap.Modal.getInstance(document.getElementById('publishModal'));
                publishModal.hide();

                // Show success message
                showError('Game published globally!', {
                    type: 'success',
                    duration: 3000
                });

                // Refresh page to show new status
                setTimeout(() => location.reload(), 1500);
            } else {
                throw new Error(data.error || 'Failed to publish game');
            }

        } catch (err) {
            console.error('Failed to publish:', err);
            showError(err.message || 'Failed to publish game globally');
        }
    }

    // Add method to update share count
    updateShareCount(count) {
        if (this.shareCount) {
            this.shareCount.textContent = count;
        }
    }

    async handleCategorySelect(card) {
        const isCompleted = card.classList.contains('complete');
        const isDefeated = card.classList.contains('defeated');

        // Add this section to manage active state
        document.querySelectorAll('.category-card').forEach(c => 
            c.classList.remove('active')
        );
        card.classList.add('active');

        this.currentCategory = card.dataset.categoryId;
        
        // Show game form section
        const gameFormSection = document.querySelector('.game-form-section');
        if (gameFormSection) {
            gameFormSection.classList.remove('d-none');
        }

        try {
            const response = await fetch(`/game/${this.gameId}/category/${this.currentCategory}`);
            const data = await response.json();
            
            if (data.success) {
                // Update Tina's question
                const questionElement = document.getElementById('activeQuestion');
                if (questionElement) {
                    questionElement.textContent = data.category.question;
                }

                if (isCompleted || isDefeated) {
                    // For completed/defeated categories, show read-only view
                    this.displayReadOnlyCategory(data.category);
                } else {
                    // Initialize attempt count and remaining attempts display
                    this.attemptCount = 0;
                    this.updateAttemptsRemaining();

                    // Update attempt count and remaining points based on previous attempts
                    if (data.category.attempts && data.category.attempts.length > 0) {
                        this.attemptCount = Math.max(...data.category.attempts.map(a => a.attempt_number));
                        this.remainingPoints = Math.max(100 - (this.attemptCount * 20), 0);
                        this.updateAttemptsRemaining();  // Update display again with actual attempts
                    }

                    this.displayAnswerChoices(data.category);
                    this.displayPreviousAttempts(data.category.attempts);
                }
            } else {
                throw new Error(data.error || 'Failed to load category');
            }
        } catch (error) {
            console.error('Error loading category:', error);
            showError('Failed to load category');
        }
    }

    // Add new method for read-only display
    displayReadOnlyCategory(category) {
        if (!this.answerChoicesContainer) return;
        if (!this.attemptsContainer) return;

        // Clear existing content
        this.answerChoicesContainer.innerHTML = '';
        this.attemptsContainer.innerHTML = '';

        const isCompleted = category.attempts?.some(a => a.is_correct);
        
        // Show correct answer
        const correctAnswerHtml = `
            <div class="mb-4">
                <h5 class="mb-2">Correct Answer:</h5>
                <div class="answer-choice correct disabled">
                    <span class="choice-letter me-2">✓</span>
                    ${category.answer}
                </div>
            </div>
        `;
        this.answerChoicesContainer.innerHTML = correctAnswerHtml;

        // Show attempts for this category only
        if (category.attempts && category.attempts.length > 0) {
            // Sort attempts by attempt number
            const sortedAttempts = [...category.attempts].sort((a, b) => a.attempt_number - b.attempt_number);
            
            sortedAttempts.forEach(attempt => {
                const attemptElement = document.createElement('div');
                attemptElement.className = `attempt-card mb-2 ${attempt.is_correct ? 'bg-success-subtle' : 'wrong'}`;
                
                const pointsDisplay = attempt.is_correct ? 
                    `<div class="text-success">
                        <i class="fas fa-check-circle me-1"></i>+${attempt.points_earned} points
                    </div>` :
                    `<div class="text-danger">
                        <i class="fas fa-times-circle me-1"></i>-${attempt.point_deduction} points
                    </div>`;

                attemptElement.innerHTML = `
                    <div class="d-flex justify-content-between align-items-center">
                        <div>
                            <p class="mb-1"><strong>Selected:</strong> ${attempt.selected_answer}</p>
                            <p class="mb-0 small">
                                <span class="badge bg-secondary me-2">
                                    Attempt ${attempt.attempt_number}/3
                                </span>
                                ${attempt.formatted_time || 'just now'}
                            </p>
                        </div>
                        ${pointsDisplay}
                    </div>
                `;

                this.attemptsContainer.appendChild(attemptElement);
            });
        }

        // Update attempts remaining display
        if (this.attemptsRemainingElement) {
            this.attemptsRemainingElement.textContent = '0 attempts remaining';
        }
    }

    displayAnswerChoices(category) {
        if (!this.answerChoicesContainer) return;

        // Clear existing choices
        this.answerChoicesContainer.innerHTML = '';

        // Combine and shuffle answers
        const allChoices = [
            category.answer,
            ...category.answer_choices
        ];
        this.shuffleArray(allChoices);

        // Get point deduction based on difficulty
        const pointDeduction = this.getPointDeduction();

        // Create buttons for each choice
        allChoices.forEach((choice, index) => {
            const button = document.createElement('div');
            button.className = 'col-md-6';
            button.innerHTML = `
                <button class="answer-choice w-100 text-start" data-answer="${choice}">
                    <span class="choice-letter me-2">${String.fromCharCode(65 + index)}.</span>
                    ${choice}
                    <span class="points-indicator"></span>
                </button>
            `;

            const answerButton = button.querySelector('.answer-choice');
            
            // Check if this choice was previously selected incorrectly
            const wasIncorrectlySelected = category.attempts?.some(attempt => 
                attempt.selected_answer === choice && !attempt.is_correct
            );
            
            if (wasIncorrectlySelected) {
                answerButton.classList.add('incorrect');
                answerButton.disabled = true;
                const pointsIndicator = answerButton.querySelector('.points-indicator');
                if (pointsIndicator) {
                    pointsIndicator.textContent = `-${pointDeduction} points`;
                    pointsIndicator.classList.add('negative');
                }
            }

            // If not already marked incorrect, add click handler
            if (!wasIncorrectlySelected) {
                answerButton.addEventListener('click', () => this.handleAnswerSelect(choice));
            }

            this.answerChoicesContainer.appendChild(button);
        });
    }

    async handleAnswerSelect(selectedAnswer) {
        // Add check for max attempts
        if (this.attemptCount >= this.maxAttempts) {
            return;
        }

        this.attemptCount++;
        const pointsForThis = this.remainingPoints;

        try {
            console.log('Submitting attempt:', {
                category_id: this.currentCategory,
                selected_answer: selectedAnswer,
                attempt_number: this.attemptCount
            });

            const response = await fetch('/game/attempt', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    category_id: this.currentCategory,
                    selected_answer: selectedAnswer,
                    attempt_number: this.attemptCount
                })
            });

            const data = await response.json();
            console.log('Server response:', data);
            
            if (data.success) {
                this.handleAttemptResult(data, selectedAnswer);
            } else {
                throw new Error(data.error || 'Failed to submit answer');
            }
        } catch (error) {
            console.error('Error submitting answer:', error);
            showError('Failed to submit answer');
        }
    }

    updateAttemptsRemaining() {
        if (this.attemptsRemainingElement) {
            const remaining = this.maxAttempts - this.attemptCount;
            this.attemptsRemainingElement.textContent = 
                `${remaining} ${remaining === 1 ? 'attempt' : 'attempts'} remaining`;
        }
    }

    handleAttemptResult(data, selectedAnswer) {
        // Update points
        if (!data.is_correct) {
            this.remainingPoints -= data.point_deduction;
        }

        // Update attempts remaining after each attempt
        this.updateAttemptsRemaining();

        if (!data.is_correct && this.attemptCount >= this.maxAttempts) {
            // Pass the category data including the correct answer
            this.handleMaxAttemptsReached({
                category_id: this.currentCategory,
                answer: data.correct_answer  // We need this from the server
            });
        }

        // Update UI for selected answer
        const answerButton = this.answerChoicesContainer
            .querySelector(`[data-answer="${selectedAnswer}"]`);
        
        if (answerButton) {
            answerButton.classList.add(data.is_correct ? 'correct' : 'incorrect');
            answerButton.disabled = true;

            // Show points indicator
            const pointsIndicator = answerButton.querySelector('.points-indicator');
            if (pointsIndicator) {
                if (data.is_correct) {
                    pointsIndicator.textContent = `+${data.points} points`;
                    pointsIndicator.classList.add('positive');
                } else {
                    pointsIndicator.textContent = `-${data.point_deduction} points`;
                    pointsIndicator.classList.add('negative');
                }
            }
        }

        // Add attempt to history
        this.addAttemptToHistory({
            selected_answer: selectedAnswer,
            is_correct: data.is_correct,
            points: data.points,
            attempt_number: this.attemptCount,
            formatted_time: 'just now'
        });

        if (data.is_correct || this.attemptCount >= 6) {
            // Pass all necessary data
            this.handleCategoryComplete({
                ...data,
                category_id: this.currentCategory,
                attempts: this.attemptCount,
                total_points: data.total_points,
                game_completed: data.game_completed
            });
        }
    }

    getPointDeduction() {
        const difficultyBadge = document.querySelector('.difficulty-badge');
        const difficulty = difficultyBadge ? difficultyBadge.textContent.toLowerCase().trim() : 'medium';
        return this.difficultyDeductions[difficulty] || 20;  // Default to medium if not found
    }

    addAttemptToHistory(attempt) {
        if (!this.attemptsContainer) return;

        // Clear any existing "no attempts" message
        if (this.attemptsContainer.querySelector('.text-center.text-muted')) {
            this.attemptsContainer.innerHTML = '';
        }

        const attemptElement = document.createElement('div');
        attemptElement.className = `attempt-card mb-2 ${attempt.is_correct ? 'bg-success-subtle' : 'wrong'}`;
        
        const pointsDisplay = attempt.is_correct ? 
            `<div class="text-success">
                <i class="fas fa-check-circle me-1"></i>
                +${attempt.points} points
                <small class="text-muted">(${attempt.multiplier}x multiplier)</small>
            </div>` :
            `<div class="text-danger">
                <i class="fas fa-times-circle me-1"></i>
                -${this.getPointDeduction()} points
            </div>`;

        attemptElement.innerHTML = `
            <div class="d-flex justify-content-between align-items-center">
                <div>
                    <p class="mb-1"><strong>Selected:</strong> ${escapeHtml(attempt.selected_answer)}</p>
                    <p class="mb-0 small">
                        <span class="badge bg-secondary me-2">
                            Attempt ${attempt.attempt_number}/3
                        </span>
                        ${attempt.formatted_time || 'just now'}
                    </p>
                </div>
                ${pointsDisplay}
            </div>
        `;

        // Insert at the beginning of the container
        this.attemptsContainer.insertBefore(attemptElement, this.attemptsContainer.firstChild);
    }

    handleCategoryComplete(data) {
        const categoryCard = document.querySelector(`[data-category-id="${this.currentCategory}"]`);
        if (categoryCard) {
            categoryCard.classList.add('complete');
            categoryCard.classList.remove('active');
        }

        // Update total points in header
        const pointsBadge = document.querySelector('.badge.bg-light.text-dark');
        if (pointsBadge) {
            pointsBadge.innerHTML = `<i class="fas fa-trophy me-1"></i>${data.total_points} points`;
        }

        // Hide game form section
        const gameFormSection = document.querySelector('.game-form-section');
        if (gameFormSection) {
            gameFormSection.classList.add('d-none');
        }

        // Update progress
        this.updateTotalProgress();
        
        // Call handleCorrectGuess to handle completion if needed
        this.handleCorrectGuess(data);
    }

    // Utility method to shuffle array
    shuffleArray(array) {
        for (let i = array.length - 1; i > 0; i--) {
            const j = Math.floor(Math.random() * (i + 1));
            [array[i], array[j]] = [array[j], array[i]];
        }
        return array;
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
        
        // Check if game is complete (5 total between victories and defeats)
        const totalProgress = document.querySelectorAll('.category-card.complete, .category-card.defeated').length;
        if (totalProgress === 5) {
            // Automatically complete the game
            fetch(`/game/${this.gameId}/complete`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                }
            }).then(response => {
                if (!response.ok) {
                    console.error('Error completing game');
                }
                // Refresh leaderboard if it exists
                if (this.leaderboard && typeof this.leaderboard.fetchAndUpdate === 'function') {
                    this.leaderboard.fetchAndUpdate();
                }
            }).catch(error => {
                console.error('Error completing game:', error);
            });
        }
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

        if (isGameComplete) {
            this.handleGameCompletion(data);
        } else {
            // Show category completion modal
            document.getElementById('pointsEarned').textContent = 
                `You earned ${data.points} points!`;
            this.categoryCompleteModal.show();
        }
    }

    async handleGameCompletion(data) {
        try {
            // First mark the game session as complete
            const gameCompleteResponse = await fetch(`/game/${this.gameId}/complete`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-Requested-With': 'XMLHttpRequest'
                }
            });

            if (!gameCompleteResponse.ok) {
                throw new Error('Failed to complete game session');
            }

            // Get accurate count of completed categories
            const completedCategories = document.querySelectorAll('.category-card.complete').length;
            this.correctCategories = completedCategories;

            // Check for advancement eligibility (4/5 correct needed)
            const canAdvance = completedCategories >= 4;
            
            // Different completion messages based on performance
            let modalTitle, modalMessage;
            if (this.currentDifficulty === 'hard') {
                modalTitle = 'Challenge Complete!';
                modalMessage = `Congratulations! You've completed the hardest difficulty with ${completedCategories}/5 correct!`;
            } else {
                modalTitle = 'Level Complete!';
                modalMessage = `You completed this level with ${completedCategories}/5 correct. ${canAdvance ? "You've qualified for the next difficulty!" : "4 correct answers needed to advance."}`;
            }

            // Update modal content
            document.getElementById('gameCompleteTitle').textContent = modalTitle;
            document.getElementById('gameCompleteMessage').textContent = modalMessage;
            document.getElementById('finalScore').textContent = data.total_points;

            // Mark current difficulty as completed
            await this.completeCurrentDifficulty(data.total_points, completedCategories);

            // Show advancement button if eligible
            if (canAdvance && this.currentDifficulty !== 'hard') {
                this.showAdvancementButton();
            }

            // Show completion modal
            this.gameCompleteModal.show();

            // Trigger confetti
            confetti({
                particleCount: 100,
                spread: 70,
                origin: { y: 0.6 }
            });

        } catch (error) {
            console.error('Error in handleGameCompletion:', error);
            showError('Failed to complete game');
        }
    }

//LANCE MODAL CLOSE CHANGES
    async completeCurrentDifficulty(points, correctCount) {
        console.log('Starting completeCurrentDifficulty:', {
            progressId: this.progressId,
            currentDifficulty: this.currentDifficulty,
            points: points,
            correctCount: correctCount
        });

        if (!this.progressId) {
            this.progressId = sessionStorage.getItem('gameProgressId');
            console.log('Recovered progress ID from session storage:', this.progressId);
        }

        if (!this.currentDifficulty) {
            this.currentDifficulty = document.querySelector('.container[data-game-id]')?.dataset.difficulty;
            console.log('Recovered difficulty from DOM:', this.currentDifficulty);
        }

        // Validate all required data is present
        if (!this.progressId || !this.currentDifficulty || points === undefined || correctCount === undefined) {
            console.error('Missing required data:', {
                progressId: this.progressId,
                difficulty: this.currentDifficulty,
                points: points,
                correctCount: correctCount
            });
            throw new Error('Missing required data');
        }

        try {
            const response = await fetch(`/challenge/progress/${this.progressId}/complete`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-Requested-With': 'XMLHttpRequest'
                },
                body: JSON.stringify({
                    difficulty: this.currentDifficulty,
                    points: points,
                    correct_count: correctCount
                })
            });

            const data = await response.json();
            if (!response.ok) {
                throw new Error(data.error || 'Failed to complete difficulty level');
            }

            // Update challenge total in header
            const challengeTotalBadge = document.querySelector('.badge.bg-purple');
            if (challengeTotalBadge && data.total_score !== undefined) {
                challengeTotalBadge.innerHTML = `<i class="fas fa-star me-1"></i>Challenge Total: ${data.total_score} points`;
            }

            return data;

        } catch (error) {
            console.error('Error completing difficulty:', error);
            showError('Failed to save completion status');
            throw error;
        }
    }

    showAdvancementButton() {
        // Determine next difficulty based on current
        const nextDifficulty = this.currentDifficulty === 'easy' ? 'medium' : 'hard';
        
        console.log('Showing advancement button:', {
            currentDifficulty: this.currentDifficulty,
            nextDifficulty: nextDifficulty
        });
        
        const buttonHtml = `
            <button class="btn btn-lg btn-purple advancement-button">
                <i class="fas fa-arrow-right me-2"></i>
                Continue to ${nextDifficulty.charAt(0).toUpperCase() + nextDifficulty.slice(1)} Difficulty
            </button>
        `;
        
        this.advancementContainer.innerHTML = buttonHtml;
        
        // Add click handler
        const advancementButton = this.advancementContainer.querySelector('.advancement-button');
        if (advancementButton) {
            advancementButton.addEventListener('click', () => this.handleAdvancement(nextDifficulty));
        }

        // Store advancement state
        if (this.progressId) {
            const storageKey = `challenge_${this.progressId}`;
            localStorage.setItem(`${storageKey}_can_advance`, 'true');
            localStorage.setItem(`${storageKey}_next_difficulty`, nextDifficulty);
            localStorage.setItem(`${storageKey}_completed_categories`, this.correctCategories.toString());
        }
    }

    async handleAdvancement(nextDifficulty) {
        if (!this.progressId) {
            console.error('No progress ID available');
            showError('Failed to advance: No progress ID');
            return;
        }

        try {
            console.log('Advancing difficulty:', {
                progressId: this.progressId,
                nextDifficulty: nextDifficulty
            });

            const response = await fetch(`/challenge/progress/${this.progressId}/advance`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-Requested-With': 'XMLHttpRequest'
                },
                body: JSON.stringify({
                    next_difficulty: nextDifficulty
                })
            });

            const data = await response.json();
            if (!response.ok) {
                throw new Error(data.error || 'Failed to advance to next difficulty');
            }

            // Clear stored advancement state before redirect
            this.clearStoredAdvancement();

            // Redirect to next difficulty
            if (data.redirect) {
                window.location.href = data.redirect;
            } else {
                throw new Error('No redirect URL provided');
            }

        } catch (error) {
            console.error('Error advancing difficulty:', error);
            showError('Failed to advance to next difficulty');
            throw error;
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
        const div = document.createElement('div');
        div.className = `attempt-card mb-2 ${attempt.is_correct ? 'bg-success-subtle' : 'wrong'}`;

        const pointsDisplay = attempt.is_correct ? 
            `<div class="text-success">
                <i class="fas fa-check-circle me-1"></i>
                +${attempt.points} points
            </div>` :
            `<div class="text-danger">
                <i class="fas fa-times-circle me-1"></i>
                -${attempt.point_deduction} points
            </div>`;  // Use point_deduction from attempt data
        
        const timeDisplay = attempt.formatted_time || 'just now';
        
        div.innerHTML = `
            <div class="d-flex justify-content-between align-items-center">
                <div>
                    <p class="mb-1"><strong>Selected:</strong> ${escapeHtml(attempt.selected_answer)}</p>
                    <p class="mb-0 small">
                        <span class="badge bg-secondary me-2">
                            Attempt ${attempt.attempt_number}/3
                        </span>
                        ${attempt.formatted_time || 'just now'}
                    </p>
                </div>
                ${pointsDisplay}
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
}

// Add to existing event listeners
document.addEventListener('DOMContentLoaded', () => {
    const gameManager = new GameManager();
    
    // Listen for share events (if using Web Share API)
    if (navigator.share) {
        const shareButtons = document.querySelectorAll('.share-native-button');
        shareButtons.forEach(button => {
            button.classList.remove('d-none');
            button.addEventListener('click', async () => {
                try {
                    await navigator.share({
                        title: 'Play my Tricky Tina game!',
                        text: 'Can you beat my score?',
                        url: document.getElementById('shareUrl').value
                    });
                } catch (err) {
                    console.error('Share failed:', err);
                }
            });
        });
    }
});