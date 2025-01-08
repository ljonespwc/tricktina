import { LeaderboardManager } from './leaderboard.js';

class HomeManager {
    constructor() {
        this.initializeElements();
        this.bindEvents();
        this.initializeLeaderboard();
    }

    initializeElements() {
        // Challenge start buttons
        this.startButtons = document.querySelectorAll('.theme-card .btn-purple');
    }

    bindEvents() {
        // Bind challenge start buttons
        this.startButtons.forEach(button => {
            button.addEventListener('click', (e) => this.handleChallengeStart(e));
        });
    }

    async handleChallengeStart(e) {
        e.preventDefault();
        const startButton = e.currentTarget;
        
        try {
            // Show loading state
            startButton.disabled = true;
            startButton.innerHTML = `
                <span class="spinner-border spinner-border-sm" role="status" aria-hidden="true"></span>
                Starting...
            `;

            // Stop leaderboard polling before redirect
            if (this.leaderboard) {
                this.leaderboard.stop();
            }

            // Redirect to the challenge
            window.location.href = startButton.href;

        } catch (error) {
            console.error('Error starting challenge:', error);
            this.showError('Failed to start challenge');
            
            // Reset button
            startButton.disabled = false;
            startButton.innerHTML = `
                <i class="fas fa-play me-2"></i>Start Challenge
            `;
        }
    }

    initializeLeaderboard() {
        this.leaderboard = new LeaderboardManager('global-leaderboard');
        this.leaderboard.start();
    }
}

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    new HomeManager();
});