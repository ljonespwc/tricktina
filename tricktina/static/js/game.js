import { showError, escapeHtml } from './utils.js';

class GameManager {
    constructor() {
        console.log('GameManager constructor starting...');
        
        // Initialize core properties first
        this.currentCategory = null;
        this.answerChoices = null;
        this.attemptCount = 0;
        this.remainingPoints = 100;
        this.maxAttempts = 3;
        this.difficultyDeductions = {
            'easy': 10,
            'medium': 20,
            'hard': 30
        };

        // Timer related properties
        this.gameTimer = null;
        this.startTime = null;
        this.elapsedTime = 0;
        this.timerDisplay = null;  // Don't get element yet
        this.isTimerRunning = false;

        // Initialize in correct order
        this.initializeElements();  // This will now handle timer initialization
        this.initializeBonusElements();  // This creates timer display with correct time
        this.initializeHintSystem();
        this.bindEvents();
    }

    initializeTimer() {
        console.log('Initializing timer...');
        const storedTime = localStorage.getItem(`game_time_${this.sessionId}`);
        console.log('Session ID:', this.sessionId);
        console.log('Stored time:', storedTime);
        
        if (storedTime) {
            console.log('Restoring time from storage');
            this.elapsedTime = parseInt(storedTime, 10);
            this.startTime = Date.now() - (this.elapsedTime * 1000);
            this.isTimerRunning = false;

            // Check if game is in progress using data attribute
            const correctCategories = parseInt(document.querySelector('.container').dataset.correctCategories) || 0;
            const hasStarted = correctCategories > 0 || storedTime > 0;  // If we have stored time, game has started
            
            if (hasStarted) {
                console.log('Game in progress (categories completed or time stored), starting timer');
                this.startTimer();
            } else {
                console.log('No progress yet, waiting for first answer');
            }
        } else {
            console.log('No stored time found');
            this.elapsedTime = 0;
            this.startTime = null;
            this.isTimerRunning = false;
        }
    }

    initializeBonusElements() {
        console.log('Initializing bonus elements, current elapsed time:', this.elapsedTime);
        
        // First check if timer display already exists
        this.timerDisplay = document.getElementById('gameTimer');
        
        // Only create timer display if it doesn't exist
        if (!this.timerDisplay) {
            const statsContainer = document.querySelector('.header-gradient .d-flex:last-child');
            if (statsContainer) {
                // Get initial time display value based on current elapsed time
                const minutes = Math.floor(this.elapsedTime / 60);
                const seconds = this.elapsedTime % 60;
                const initialTime = `${minutes}:${seconds.toString().padStart(2, '0')}`;
                
                console.log('Creating timer display with initial time:', initialTime);
                
                const timerHtml = `
                    <span class="badge bg-dark text-white" style="font-size: 1rem;">
                        <i class="fas fa-clock me-1"></i><span id="gameTimer">${initialTime}</span>
                    </span>
                `;
                statsContainer.insertAdjacentHTML('beforeend', timerHtml);
                this.timerDisplay = document.getElementById('gameTimer');
            }
        }
    }

    startTimer() {
        console.log('Starting timer...', {
            isTimerRunning: this.isTimerRunning,
            startTime: this.startTime,
            elapsedTime: this.elapsedTime,
            hasProgress: document.querySelectorAll('.category-card.complete, .category-card.defeated').length
        });
        
        if (!this.isTimerRunning) {
            // Only set new startTime if we don't have one
            if (!this.startTime) {
                console.log('Setting new start time');
                this.startTime = Date.now() - (this.elapsedTime * 1000);
            } else {
                console.log('Using existing start time');
            }
            this.isTimerRunning = true;
            this.gameTimer = setInterval(() => this.updateTimer(), 1000);
            this.updateTimer();  // Update immediately
        }
    }

    updateTimer() {
        if (!this.startTime) return;
        
        const newElapsedTime = Math.floor((Date.now() - this.startTime) / 1000);
        
        // Only update if time has changed
        if (newElapsedTime !== this.elapsedTime) {
            this.elapsedTime = newElapsedTime;
            const minutes = Math.floor(this.elapsedTime / 60);
            const seconds = this.elapsedTime % 60;
            
            if (this.timerDisplay) {
                this.timerDisplay.textContent = `${minutes}:${seconds.toString().padStart(2, '0')}`;
            }

            // Save time to localStorage
            const key = `game_time_${this.sessionId}`;
            localStorage.setItem(key, this.elapsedTime.toString());

            // Only log every 5 seconds to reduce console noise
            if (this.elapsedTime % 5 === 0) {
                console.log('Saving time:', {
                    key,
                    value: this.elapsedTime,
                    sessionId: this.sessionId
                });
            }
        }
    }

    stopTimer() {
        if (this.gameTimer) {
            clearInterval(this.gameTimer);
            this.isTimerRunning = false;
            
            // Only clear stored time if game is actually complete
            if (this.isGameComplete) {  // We'll need to add this property
                console.log('Game complete, clearing stored time');
                localStorage.removeItem(`game_time_${this.sessionId}`);
            }
        }
    }

    initializeElements() {
        console.log('Initializing elements...');
        
        // Get container with game data
        const container = document.querySelector('.container[data-game-id]');
        console.log('Found container:', container);
        
        if (container) {
            // Store all data attributes as properties
            this.gameId = container.dataset.gameId;
            this.sessionId = container.dataset.sessionId;
            this.challengeId = container.dataset.challengeId;
            this.progressId = container.dataset.progressId;
            this.currentDifficulty = container.dataset.difficulty;
            this.correctCategories = parseInt(container.dataset.correctCategories) || 0;
            
            console.log('Initialized game data:', {
                gameId: this.gameId,
                sessionId: this.sessionId,
                challengeId: this.challengeId,
                progressId: this.progressId,
                difficulty: this.currentDifficulty,
                correctCategories: this.correctCategories
            });

            // Initialize timer first, before creating display
            this.initializeTimer();
        }

        // Get other elements
        this.attemptsRemainingElement = document.getElementById('attemptsRemaining');
        this.answerChoicesContainer = document.getElementById('answerChoicesContainer');
        this.attemptsContainer = document.getElementById('attemptsContainer');
        this.activeCategoryName = document.getElementById('activeCategoryName');
        
        // Create advancement container
        this.advancementContainer = document.createElement('div');
        this.advancementContainer.className = 'text-center mt-4';
        const categoriesGrid = document.querySelector('.categories-grid');
        if (categoriesGrid) {
            categoriesGrid.after(this.advancementContainer);
            
            if (container && container.dataset.canAdvance === 'True' && container.dataset.nextDifficulty) {
                console.log("Showing advancement button for:", container.dataset.nextDifficulty);
                this.showAdvancementButton(container.dataset.nextDifficulty);
            }
        }

        this.updateTotalProgress();
        
        // Modals
        this.categoryCompleteModal = new bootstrap.Modal(document.getElementById('categoryCompleteModal'));
        this.gameCompleteModal = new bootstrap.Modal(document.getElementById('gameCompleteModal'));

        // Share-related elements
        this.shareUrlInput = document.getElementById('shareUrl');
        this.copyShareButton = document.getElementById('copyShareLink');

        // Initialize tooltips
        this.initializeTooltips();
    }

    showAdvancementButton(nextDifficulty) {
        if (!nextDifficulty) {
            console.error('Next difficulty level required');
            return;
        }

        const buttonHtml = `
            <button class="btn btn-lg btn-purple advancement-button">
                <i class="fas fa-arrow-right me-2"></i>
                Continue to the ${nextDifficulty.charAt(0).toUpperCase() + nextDifficulty.slice(1)} Level
            </button>
        `;
        
        this.advancementContainer.innerHTML = buttonHtml;
        
        // Add click handler
        const advancementButton = this.advancementContainer.querySelector('.advancement-button');
        if (advancementButton) {
            advancementButton.addEventListener('click', () => this.handleAdvancement(nextDifficulty));
        }
    }

    bindEvents() {
        // Category selection - bind to the card-body instead of the whole card
        document.querySelectorAll('.category-card .card-body').forEach(cardBody => {
            cardBody.addEventListener('click', (e) => {
                // Get the parent category card
                const card = cardBody.closest('.category-card');
                if (card) {
                    this.handleCategorySelect(card);
                }
            });
        });

        // Bind share-related events
        if (this.copyShareButton) {
            this.copyShareButton.addEventListener('click', () => this.handleCopyShare());
        }

        // Add hint system events
        this.initializeHintSystem();

        // Save time when page is unloaded
        window.addEventListener('beforeunload', (e) => {
            if (this.isTimerRunning && this.sessionId) {
                const key = `game_time_${this.sessionId}`;
                localStorage.setItem(key, this.elapsedTime.toString());
                
                // Force a sync save
                try {
                    localStorage.setItem(key, this.elapsedTime.toString());
                    console.log('Final time saved:', {
                        key,
                        value: this.elapsedTime,
                        verified: localStorage.getItem(key)
                    });
                } catch (error) {
                    console.error('Error saving final time:', error);
                }
            }
        });

        // Add a new event listener for visibility change
        document.addEventListener('visibilitychange', () => {
            if (document.hidden && this.isTimerRunning) {
                console.log('Page hidden, saving time:', this.elapsedTime);
                localStorage.setItem(`game_time_${this.sessionId}`, this.elapsedTime.toString());
            }
        });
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

    // Add these new methods to the GameManager class
    initializeHintSystem() {
        // Initialize hint button listeners
        document.querySelectorAll('.hint-button').forEach(button => {
            button.addEventListener('click', (e) => this.handleHintRequest(e));
        });

        // Initialize hint panel
        this.hintPanel = document.getElementById('hintPanel');
        this.hintText = document.getElementById('hintText');
        this.hintsRemainingElement = document.getElementById('hintsRemaining');

        // Add dismiss button listener
        const dismissButton = document.querySelector('.dismiss-hint-btn');
        if (dismissButton) {
            dismissButton.addEventListener('click', () => this.dismissHint());
        }
    }

    async handleHintRequest(e) {
        const button = e.currentTarget;
        const categoryId = button.dataset.categoryId;

        try {
            button.disabled = true;
            button.innerHTML = '<i class="fas fa-spinner fa-spin"></i>';

            const response = await fetch(`/game/hint/${categoryId}`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-Requested-With': 'XMLHttpRequest'
                }
            });

            const data = await response.json();

            if (data.success) {
                // Update hints remaining counter
                if (this.hintsRemainingElement) {
                    this.hintsRemainingElement.textContent = `${data.hints_remaining}/3`;
                }

                // Show the hint
                this.showHint(data.hint);

                // Update the container's hints_used data with server response
                const container = document.querySelector('.container[data-game-id]');
                container.dataset.hintsUsed = JSON.stringify(data.hints_used);

                // Remove all hint buttons for this difficulty
                document.querySelectorAll('.hint-button').forEach(btn => {
                    btn.remove();
                });

            } else {
                // Reset button state
                button.disabled = false;
                button.innerHTML = '<i class="fas fa-lightbulb"></i>';
                throw new Error(data.error);
            }

        } catch (error) {
            console.error('Error getting hint:', error);
            showError('Failed to get hint');
            
            // Reset button state
            button.disabled = false;
            button.innerHTML = '<i class="fas fa-lightbulb"></i>';
        }
    }

    showHint(hintText) {
        if (!this.hintPanel || !this.hintText) return;

        // Set hint text
        this.hintText.textContent = hintText;

        // Show panel with slide-up animation
        this.hintPanel.classList.add('show');

        // Add subtle highlight effect
        this.hintText.style.animation = 'highlight 2s ease-in-out';
    }

    dismissHint() {
        if (!this.hintPanel) return;
        this.hintPanel.classList.remove('show');
    }

    async handleCopyShare() {
        if (!this.shareUrlInput) return;

        try {
            // Get the base share URL
            const shareUrl = new URL(this.shareUrlInput.value);
            
            // Only add referral code if it's not already present
            if (!shareUrl.searchParams.has('ref')) {
                const container = document.querySelector('.container[data-game-id]');
                if (container && container.dataset.referralCode) {
                    shareUrl.searchParams.append('ref', container.dataset.referralCode);
                }
            }
            
            await navigator.clipboard.writeText(shareUrl.toString());
            
            // Rest of your existing visual feedback code...
            const button = this.copyShareButton;
            const originalContent = button.innerHTML;
            button.classList.add('btn-copy-success');
            button.innerHTML = '<i class="fas fa-check"></i>';
            
            confetti({
                particleCount: 30,
                spread: 40,
                origin: { y: 0.5 },
                zIndex: 2000
            });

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

    async handleCategorySelect(card) {
        const isCompleted = card.classList.contains('complete');
        const isDefeated = card.classList.contains('defeated');

        // Initialize hint panel elements
        this.hintPanel = document.getElementById('hintPanel');
        this.hintText = document.getElementById('hintText');
        this.hintsRemainingElement = document.getElementById('hintsRemaining');

        // Remove active class and hint buttons from all cards
        document.querySelectorAll('.category-card').forEach(c => {
            c.classList.remove('active');
            const existingHintBtn = c.querySelector('.hint-button');
            if (existingHintBtn) {
                existingHintBtn.remove();
            }
        });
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

                // ADDED: Remove any existing hint buttons from question container
                const questionContainer = document.querySelector('.question-container .d-flex');
                const existingHintBtn = questionContainer?.querySelector('.hint-button');
                if (existingHintBtn) {
                    existingHintBtn.remove();
                }

                    // Add hint button if available
                    if (!isCompleted && !isDefeated) {
                        // Get container data
                        const container = document.querySelector('.container[data-game-id]');
                        const difficulty = container.dataset.difficulty;
                        const hintsUsed = JSON.parse(container.dataset.hintsUsed || '{}');
                        const hintsRemaining = parseInt(container.dataset.hintsRemaining);
                        
                        // Check if hints are still available for this difficulty
                        const hintsAvailable = !hintsUsed[difficulty] && hintsRemaining > 0;
                        
                        // Only show hint button if hints are still available
                        if (hintsAvailable) {
                            const hintButton = document.createElement('button');
                            hintButton.className = 'btn btn-sm btn-outline-secondary hint-button ms-2';
                            hintButton.dataset.categoryId = this.currentCategory;
                            hintButton.innerHTML = '<i class="fas fa-lightbulb"></i>';
                            hintButton.setAttribute('title', 'Use hint');
                            
                            // Stop propagation of click event on hint button
                            hintButton.addEventListener('click', (e) => {
                                e.stopPropagation();
                                this.handleHintRequest(e);
                            });
                            
                            // Add to question container
                            const questionContainer = document.querySelector('.question-container .d-flex');
                            if (questionContainer) {
                                questionContainer.appendChild(hintButton);
                            }
                        }
                    }
                }

                if (isCompleted || isDefeated) {
                    // For completed/defeated categories, show read-only view
                    this.displayReadOnlyCategory(data.category);
                } else {
                    // Calculate and display max points
                    const difficultyConfig = {
                        'easy': 0.8,
                        'medium': 1.0,
                        'hard': 1.5
                    };
                    const maxPoints = Math.floor(100 * difficultyConfig[this.currentDifficulty]);
                    const maxPointsElement = document.getElementById('maxPoints');
                    if (maxPointsElement) {
                        maxPointsElement.textContent = `${maxPoints}`;
                    }

                    // Initialize attempt count and remaining attempts display
                    this.attemptCount = 0;
                    this.updateAttemptsRemaining();

                    // Update attempt count and remaining points based on previous attempts
                    if (data.category.attempts && data.category.attempts.length > 0) {
                        this.attemptCount = Math.max(...data.category.attempts.map(a => a.attempt_number));
                        this.remainingPoints = Math.max(100 - (this.attemptCount * 20), 0);
                        this.updateAttemptsRemaining();
                    }

                    // Clear answer choices container explicitly
                    if (this.answerChoicesContainer) {
                        this.answerChoicesContainer.innerHTML = '';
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

        // Calculate total attempts and points for stats
        const totalAttempts = category.attempts ? category.attempts.length : 0;
        const correctAttempt = category.attempts?.find(a => a.is_correct);
        const points = correctAttempt ? correctAttempt.points_earned : 0;

        // Add stats to category card
        const categoryCard = document.querySelector(`[data-category-id="${category.id}"]`);
        if (categoryCard) {
            const cardBody = categoryCard.querySelector('.card-body');
            if (cardBody) {
                // Check if stats div already exists
                let statsDiv = cardBody.querySelector('.small.text-muted');
                if (!statsDiv) {
                    const statsHtml = `
                        <div class="mt-2 small text-muted">
                            <div>Points: ${points}</div>
                            <div>Attempts: ${totalAttempts}</div>
                        </div>
                    `;
                    cardBody.insertAdjacentHTML('beforeend', statsHtml);
                }
            }
        }

        // Show attempts for this category only
        if (category.attempts && category.attempts.length > 0) {
            // Rest of your existing attempts display code...
            const sortedAttempts = [...category.attempts].sort((a, b) => a.attempt_number - b.attempt_number);
            
            const difficultyConfig = {
                'easy': { deduction: 10, multiplier: 0.8 },
                'medium': { deduction: 20, multiplier: 1.0 },
                'hard': { deduction: 30, multiplier: 1.5 }
            };
            
            sortedAttempts.forEach(attempt => {
                const attemptElement = document.createElement('div');
                attemptElement.className = `attempt-card mb-2 ${attempt.is_correct ? 'bg-success-subtle' : 'wrong'}`;
                
                const remainingPoints = Math.max(100 - (attempt.attempt_number * category.point_deduction), 0);
                const potentialPoints = Math.floor(remainingPoints * difficultyConfig[this.currentDifficulty].multiplier);
                
                const pointsDisplay = attempt.is_correct ? 
                    `<div class="text-success">
                        <i class="fas fa-check-circle me-1"></i>
                        +${attempt.points_earned} points
                    </div>` :
                    `<div class="text-${remainingPoints > 0 ? 'warning' : 'danger'}">
                        <i class="fas fa-hourglass-half me-1"></i>
                        ${remainingPoints > 0 ? 
                            `${potentialPoints} points remaining` : 
                            'No points remaining'}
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

        this.answerChoicesContainer.innerHTML = '';

        // Combine and shuffle answers
        const allChoices = [
            category.answer,
            ...category.answer_choices
        ];
        this.shuffleArray(allChoices);

        // Create buttons for each choice
        allChoices.forEach((choice, index) => {
            const button = document.createElement('div');
            button.className = 'col-md-6';
            
            // Use textContent for safe text insertion
            const answerButton = document.createElement('button');
            answerButton.className = 'answer-choice w-100 text-start';
            answerButton.dataset.answer = choice;

            const letterSpan = document.createElement('span');
            letterSpan.className = 'choice-letter me-2';
            letterSpan.textContent = `${String.fromCharCode(65 + index)}.`;
            
            const pointsSpan = document.createElement('span');
            pointsSpan.className = 'points-indicator';

            answerButton.appendChild(letterSpan);
            answerButton.appendChild(document.createTextNode(choice));
            answerButton.appendChild(pointsSpan);
            button.appendChild(answerButton);

            // Check for previous incorrect attempts
            const wasIncorrectlySelected = category.attempts?.some(attempt => 
                attempt.selected_answer.trim() === choice.trim() && !attempt.is_correct
            );
            
            if (wasIncorrectlySelected) {
                answerButton.classList.add('incorrect');
                answerButton.disabled = true;
            } else {
                answerButton.addEventListener('click', () => this.handleAnswerSelect(choice));
            }

            this.answerChoicesContainer.appendChild(button);
        });
    }

    async handleAnswerSelect(selectedAnswer) {
        if (this.attemptCount === 0 && !this.isTimerRunning && !this.startTime) {
            console.log('First answer of new game, starting timer');
            this.startTimer();
        }

        if (this.attemptCount >= this.maxAttempts || this.isSubmitting) {
            return;
        }

        // Prevent double submissions
        this.isSubmitting = true;
        
        // Only disable the clicked button
        const clickedButton = this.answerChoicesContainer.querySelector(`[data-answer="${selectedAnswer}"]`);
        if (clickedButton) {
            clickedButton.disabled = true;
        }

        try {
            this.attemptCount++;
            
            const response = await fetch('/game/attempt', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    category_id: this.currentCategory,
                    selected_answer: selectedAnswer.trim(),
                    attempt_number: this.attemptCount
                })
            });

            const data = await response.json();
            
            if (data.success) {
                this.handleAttemptResult(data, selectedAnswer);
            } else {
                throw new Error(data.error || 'Failed to submit answer');
            }
        } catch (error) {
            console.error('Error submitting answer:', error);
            showError('Failed to submit answer');
            
            // Re-enable only the clicked button on error
            if (clickedButton) {
                clickedButton.disabled = false;
            }
            this.attemptCount--;
        } finally {
            this.isSubmitting = false;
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
            .querySelector(`.answer-choice[data-answer="${CSS.escape(selectedAnswer)}"]`);
        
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
                    // pointsIndicator.textContent = `-${data.point_deduction} points`;
                    // pointsIndicator.classList.add('negative');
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
        
        // Calculate remaining points
        const difficultyConfig = {
            'easy': { deduction: 10, multiplier: 0.8 },
            'medium': { deduction: 20, multiplier: 1.0 },
            'hard': { deduction: 30, multiplier: 1.5 }
        };
        
        const remainingPoints = Math.max(100 - (attempt.attempt_number * this.getPointDeduction()), 0);
        const potentialPoints = Math.floor(remainingPoints * difficultyConfig[this.currentDifficulty].multiplier);
        
        const pointsDisplay = attempt.is_correct ? 
            `<div class="text-success">
                <i class="fas fa-check-circle me-1"></i>
                +${attempt.points} points
            </div>` :
            `<div class="text-warning">
                <i class="fas fa-hourglass-half me-1"></i>
                ${potentialPoints} points remaining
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
            categoryCard.querySelector('.hint-button')?.remove();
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
            categoryCard.querySelector('.hint-button')?.remove();
                
            const badgeHtml = `
                <span class="badge bg-danger">
                    <i class="fas fa-times me-1"></i>Defeated
                </span>
            `;
            categoryCard.querySelector('.card-body > div').insertAdjacentHTML('beforeend', badgeHtml);
            
            // Add category stats for defeated category
            const statsHtml = `
                <div class="mt-2 small text-muted">
                    <div>Points: 0</div>
                    <div>Attempts: ${this.attemptCount}</div>
                </div>
            `;
            categoryCard.querySelector('.card-body').insertAdjacentHTML('beforeend', statsHtml);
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
        const completedCount = document.querySelectorAll('.category-card.complete').length;
        const defeatedCount = document.querySelectorAll('.category-card.defeated').length;
        const totalProgress = completedCount + defeatedCount;
        
        if (totalProgress === 5) {
            // Handle game completion
            const gameData = {
                total_points: parseInt(document.querySelector('.badge.bg-light.text-dark').textContent.match(/\d+/)[0]),
                game_completed: true
            };
            
            this.handleGameCompletion({
                ...gameData,
                category_id: data.category_id,
                attempts: this.attemptCount,
                points: 0  // No points for defeated category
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
        this.stopTimer();

        try {
            // First mark the game session as complete and get server data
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

            const gameCompleteData = await gameCompleteResponse.json();
            
            // Use server-provided values
            const progressId = gameCompleteData.progressId;
            const difficulty = gameCompleteData.difficulty;

            if (!progressId || !difficulty) {
                throw new Error('Missing required game completion data from server');
            }

            // Get accurate count of completed categories
            const completedCategories = document.querySelectorAll('.category-card.complete').length;
            this.correctCategories = completedCategories;

            // Check for advancement eligibility (4/5 correct needed)
            const canAdvance = completedCategories >= 4;

            // Different completion messages based on performance
            let modalTitle, modalMessage;
            if (difficulty === 'hard') {
                modalTitle = 'Challenge Complete!';
                modalMessage = `Congratulations! You've completed the hardest difficulty with ${completedCategories}/5 correct!`;
            } else {
                modalTitle = 'Level Complete!';
                modalMessage = `You completed this level with ${completedCategories}/5 correct. ${canAdvance ? "You've qualified for the next level!" : "4 correct answers needed to advance."}`;
            }

            // Update modal content
            document.getElementById('gameCompleteTitle').textContent = modalTitle;
            document.getElementById('gameCompleteMessage').textContent = modalMessage;

            // Update completion modal content
            const modalBody = document.querySelector('#gameCompleteModal .modal-body');
            if (modalBody) {
                const baseScore = data.total_points;
                const bonusData = gameCompleteData.bonus_data || {};
                const totalBonus = bonusData.total_bonus_points || 0;
                const grandTotal = baseScore + totalBonus;

                // Update base score
                document.getElementById('baseScore').textContent = baseScore;

                // Update bonus items
                const bonusItems = document.getElementById('bonusItems');
                bonusItems.innerHTML = `
                    ${bonusData.perfect_score_bonus ? `
                        <div class="text-success">
                            <i class="fas fa-star me-2"></i>Perfect Score: +${bonusData.perfect_score_bonus}
                        </div>
                    ` : ''}
                    ${bonusData.speed_bonus ? `
                        <div class="text-info">
                            <i class="fas fa-bolt me-2"></i>Speed Bonus: +${bonusData.speed_bonus}
                        </div>
                    ` : ''}
                    ${(bonusData.perfect_score_bonus || bonusData.speed_bonus) ? `
                        <div class="text-purple mt-2">
                            Total Bonus: +${totalBonus}
                        </div>
                    ` : ''}
                `;

                // Update final score
                document.getElementById('finalScore').textContent = grandTotal;
            }

            // Mark current difficulty as completed using server-provided values
            await this.completeCurrentDifficulty(data.total_points, completedCategories, progressId, difficulty);

            // Show advancement button if eligible
            if (canAdvance && difficulty !== 'hard') {
                const nextDifficulty = difficulty === 'easy' ? 'medium' : 'hard';
                this.showAdvancementButton(nextDifficulty);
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
            throw error; // Re-throw to handle in calling function if needed
        }
    }

    async completeCurrentDifficulty(points, correctCount, progressId, difficulty) {
        console.log('Starting completeCurrentDifficulty:', {
            progressId,
            difficulty,
            points,
            correctCount
        });

        // Validate all required data is present
        if (!progressId || !difficulty || points === undefined || correctCount === undefined) {
            console.error('Missing required data:', {
                progressId,
                difficulty,
                points,
                correctCount
            });
            throw new Error('Missing required data');
        }

        try {
            const response = await fetch(`/challenge/progress/${progressId}/complete`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-Requested-With': 'XMLHttpRequest'
                },
                body: JSON.stringify({
                    difficulty,
                    points,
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

    async handleAdvancement(nextDifficulty) {
        if (!this.progressId || !nextDifficulty) {
            console.error('Missing required advancement data');
            showError('Failed to advance: Missing required data');
            return;
        }

        try {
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
                throw new Error(data.error || 'Failed to advance to next level');
            }

            // Redirect to next difficulty
            if (data.redirect) {
                window.location.href = data.redirect;
            } else {
                throw new Error('No redirect URL provided');
            }

        } catch (error) {
            console.error('Error advancing difficulty:', error);
            showError('Failed to advance to next level');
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

        // Calculate remaining points
        const difficultyConfig = {
            'easy': { deduction: 10, multiplier: 0.8 },
            'medium': { deduction: 20, multiplier: 1.0 },
            'hard': { deduction: 30, multiplier: 1.5 }
        };
        
        // Calculate base points remaining for NEXT attempt
        const basePoints = 100 - (attempt.attempt_number * attempt.point_deduction);
        const potentialPoints = Math.floor(basePoints * difficultyConfig[this.currentDifficulty].multiplier);

        const pointsDisplay = attempt.is_correct ? 
            `<div class="text-success">
                <i class="fas fa-check-circle me-1"></i>
                +${attempt.points_earned} points
            </div>` :
            `<div class="text-warning">
                <i class="fas fa-hourglass-half me-1"></i>
                ${potentialPoints} points remaining
            </div>`;
        
        const timeDisplay = attempt.formatted_time || 'just now';
        
        div.innerHTML = `
            <div class="d-flex justify-content-between align-items-center">
                <div>
                    <p class="mb-1"><strong>Selected:</strong> ${escapeHtml(attempt.selected_answer)}</p>
                    <p class="mb-0 small">
                        <span class="badge bg-secondary me-2">
                            Attempt ${attempt.attempt_number}/3
                        </span>
                        ${timeDisplay}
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
                    const shareUrl = new URL(document.getElementById('shareUrl').value);
                    
                    // Add referral code if available
                    const container = document.querySelector('.container[data-game-id]');
                    if (container && container.dataset.referralCode) {
                        shareUrl.searchParams.append('ref', container.dataset.referralCode);
                    }

                    await navigator.share({
                        title: 'Play my Tricky Tina game!',
                        text: 'Can you beat my score?',
                        url: shareUrl.toString()
                    });
                } catch (err) {
                    console.error('Share failed:', err);
                }
            });
        });
    }
});