import { LeaderboardManager } from './leaderboard.js';

class HomeManager {
    constructor() {
        this.initializeElements();
        this.bindEvents();
        this.initializeLeaderboard();
    }

    initializeElements() {
        // Subject cards
        this.subjectCards = document.querySelectorAll('.subject-card');
        
        // New game form elements (if they exist)
        this.newGameForm = document.getElementById('newGameForm');
        this.subjectSelect = document.getElementById('subjectSelect');
    }

    bindEvents() {
        // Bind subject card clicks
        this.subjectCards.forEach(card => {
            card.addEventListener('click', (e) => this.handleSubjectClick(e));
        });

        // Bind new game form submission if it exists
        if (this.newGameForm) {
            this.newGameForm.addEventListener('submit', (e) => this.handleNewGame(e));
        }
    }

    initializeLeaderboard() {
        // Initialize global leaderboard
        this.leaderboard = new LeaderboardManager('global-leaderboard');
        this.leaderboard.start();
    }

    async handleSubjectClick(e) {
        const card = e.currentTarget;
        const subjectId = card.dataset.subjectId;
        const startButton = card.querySelector('.start-game-btn');

        if (!subjectId || !startButton) return;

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
                body: JSON.stringify({ subject_id: subjectId })
            });

            const data = await response.json();

            if (data.success) {
                // Redirect to the new game
                window.location.href = `/game/${data.game_id}`;
            } else {
                throw new Error(data.error || 'Failed to create game');
            }

        } catch (error) {
            console.error('Error creating game:', error);
            this.showError('Failed to start game. Please try again.');
            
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
            container.appendChild(errorDiv);  // Fallback if no card is found
        }
    }

    async handleNewGame(e) {
        e.preventDefault();
        
        const submitButton = this.newGameForm.querySelector('button[type="submit"]');
        const subjectId = this.subjectSelect.value;

        if (!subjectId) {
            this.showError('Please select a subject');
            return;
        }

        try {
            submitButton.disabled = true;
            submitButton.innerHTML = `
                <span class="spinner-border spinner-border-sm" role="status" aria-hidden="true"></span>
                Creating Game...
            `;

            const response = await fetch('/game/new', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({ subject_id: subjectId })
            });

            const data = await response.json();

            if (data.success) {
                window.location.href = `/game/${data.game_id}`;
            } else {
                throw new Error(data.error || 'Failed to create game');
            }

        } catch (error) {
            console.error('Error creating game:', error);
            this.showError('Failed to create game. Please try again.');
            
            // Reset button
            submitButton.disabled = false;
            submitButton.innerHTML = 'Create Game';
        }
    }
}

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    new HomeManager();
});