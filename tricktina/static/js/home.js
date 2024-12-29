import { LeaderboardManager } from './leaderboard.js';

class HomeManager {
    constructor() {
        this.initializeElements();
        this.bindEvents();
        this.initializeLeaderboard();
    }

    initializeElements() {
        // Challenge start buttons
        this.startButtons = document.querySelectorAll('.challenge-card .btn-purple');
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

    showError(message) {
        const errorDiv = document.createElement('div');
        errorDiv.className = 'alert alert-danger alert-dismissible fade show';
        errorDiv.innerHTML = `
            ${this.escapeHtml(message)}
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

    escapeHtml(unsafe) {
        return unsafe
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }
}

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    new HomeManager();
});