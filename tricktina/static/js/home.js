import { LeaderboardManager } from './leaderboard.js';

class HomeManager {
    constructor() {
        this.initializeElements();
        this.bindEvents();
        this.initializeLeaderboard();
        this.initializeGlobalGames();
    }

    initializeElements() {
        // Subject cards
        this.subjectCards = document.querySelectorAll('.subject-card');
        
        // Global game elements
        this.globalGameCards = document.querySelectorAll('.global-game-card');
    }

    bindEvents() {
        // Bind subject card start buttons
        this.subjectCards.forEach(card => {
            const startButton = card.querySelector('.start-game-btn');
            if (startButton) {
                startButton.addEventListener('click', (e) => this.handleGameStart(e, card));
            }
        });
    }

    async handleGameStart(e, card) {
        e.preventDefault();
        const startButton = e.currentTarget;
        const subjectId = card.dataset.subjectId;

        // Get selected difficulty
        const selectedDifficulty = card.querySelector(`input[name="difficulty-${subjectId}"]:checked`);
        
        if (!selectedDifficulty) {
            this.showError('Please select a difficulty level');
            return;
        }

        try {
            startButton.disabled = true;
            startButton.innerHTML = `
                <span class="spinner-border spinner-border-sm" role="status" aria-hidden="true"></span>
                Starting...
            `;

            const response = await fetch('/game/new', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ 
                    subject_id: subjectId,
                    difficulty: selectedDifficulty.value
                })
            });

            const data = await response.json();

            if (data.success && data.redirect) {
                // Stop leaderboard polling before redirect
                if (this.leaderboard) {
                    this.leaderboard.stop();
                }
                window.location.href = data.redirect;
                return;
            } 
            
            // Handle error case
            startButton.disabled = false;
            startButton.innerHTML = `<i class="fas fa-play me-2"></i>Start Game`;
            this.showError(data.error || 'Failed to create game');

        } catch (error) {
            console.error('Error creating game:', error);
            this.showError('Failed to create game');
            
            // Reset button
            startButton.disabled = false;
            startButton.innerHTML = `
                <i class="fas fa-play me-2"></i>Start Game
            `;
        }
    }

    showError(message) {
        const errorDiv = document.createElement('div');
        errorDiv.className = 'alert alert-danger alert-dismissible fade show';
        errorDiv.innerHTML = `
            ${message}
            <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        `;
        
        // Find the first card in the container
        const container = document.querySelector('.container');
        const firstCard = container.querySelector('.card');
        if (firstCard) {
            container.insertBefore(errorDiv, firstCard);
        } else {
            container.appendChild(errorDiv);
        }

        // Auto-dismiss after 5 seconds
        setTimeout(() => {
            errorDiv.remove();
        }, 5000);
    }

    initializeLeaderboard() {
        this.leaderboard = new LeaderboardManager('global-leaderboard');
        this.leaderboard.start();
    }

    initializeGlobalGames() {
        // Existing global games initialization code remains the same
        this.globalGameCards.forEach(card => {
            const playButton = card.querySelector('.btn-purple');
            if (playButton) {
                playButton.addEventListener('click', async (e) => {
                    e.preventDefault();
                    const shareCode = playButton.dataset.shareCode;
                    
                    try {
                        playButton.disabled = true;
                        playButton.innerHTML = `
                            <span class="spinner-border spinner-border-sm"></span>
                            Starting...
                        `;
                        
                        window.location.href = playButton.href;
                    } catch (error) {
                        console.error('Error starting shared game:', error);
                        this.showError('Failed to start shared game');
                        
                        playButton.disabled = false;
                        playButton.innerHTML = `
                            <i class="fas fa-play me-1"></i>Play
                        `;
                    }
                });
            }
        });
    }
}

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    new HomeManager();
});