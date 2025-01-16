class VoteManager {
    constructor() {
        this.initializeElements();
        this.bindEvents();
        this.availableVotes = parseInt(document.querySelector('.badge.bg-purple').textContent.match(/\d+/)[0]) || 0;
    }

    initializeElements() {
        this.voteCards = document.querySelectorAll('.vote-card');
        this.isSubmitting = false;
    }

    bindEvents() {
        this.voteCards.forEach(card => {
            const increaseBtn = card.querySelector('.increase-vote');
            const decreaseBtn = card.querySelector('.decrease-vote');
            
            if (increaseBtn) {
                increaseBtn.addEventListener('click', () => this.handleVoteChange(card, 1));
            }
            if (decreaseBtn) {
                decreaseBtn.addEventListener('click', () => this.handleVoteChange(card, -1));
            }
        });
    }

    async handleVoteChange(card, change) {
        if (this.isSubmitting) return;
        
        const challengeId = card.dataset.challengeId;
        const voteCount = card.querySelector('.vote-count');
        const currentVotes = parseInt(voteCount.textContent);
        const increaseBtn = card.querySelector('.increase-vote');
        const decreaseBtn = card.querySelector('.decrease-vote');

        // Validate vote change
        if (change > 0 && this.availableVotes <= 0) {
            this.showError('No votes available');
            return;
        }
        if (change < 0 && currentVotes <= 0) {
            this.showError('No votes to remove');
            return;
        }

        try {
            this.isSubmitting = true;
            this.setLoading(card, true);

            const response = await fetch('/votes/cast', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'X-Requested-With': 'XMLHttpRequest'
                },
                body: JSON.stringify({
                    challenge_id: challengeId,
                    change: change
                })
            });

            const data = await response.json();
            
            if (!response.ok) {
                throw new Error(data.error || 'Failed to update vote');
            }

            // Update user's vote count
            voteCount.textContent = data.new_vote_count;
            
            // Update available votes in both navbar and header
            this.availableVotes = data.available_votes;
            
            // Always show navbar vote count, even at zero
            const navbarVoteCount = document.querySelector('.nav-link .badge.bg-purple');
            if (navbarVoteCount) {
                navbarVoteCount.textContent = data.available_votes;
                navbarVoteCount.style.display = ''; // Ensure it's always visible
            }
            
            // Update header vote count
            const headerVoteCount = document.querySelector('.header-gradient .badge.bg-purple');
            if (headerVoteCount) {
                headerVoteCount.innerHTML = `<i class="fas fa-vote-yea me-1"></i>${data.available_votes} votes available`;
            }

            // Update total votes display for this card
            const totalVotes = card.querySelector('.total-votes');
            if (totalVotes) {
                totalVotes.textContent = data.total_challenge_votes;
            }

            // Update all increase buttons based on available votes
            document.querySelectorAll('.increase-vote').forEach(button => {
                button.disabled = this.availableVotes <= 0;
            });

            // Update this card's decrease button
            decreaseBtn.disabled = data.new_vote_count <= 0;

        } catch (error) {
            console.error('Error updating vote:', error);
            this.showError(error.message || 'Failed to update vote');
        } finally {
            this.isSubmitting = false;
            this.setLoading(card, false);
        }
    }

    updateButtonStates() {
        this.voteCards.forEach(card => {
            const increaseBtn = card.querySelector('.increase-vote');
            const decreaseBtn = card.querySelector('.decrease-vote');
            const currentVotes = parseInt(card.querySelector('.vote-count').textContent);

            if (increaseBtn) {
                increaseBtn.disabled = this.availableVotes <= 0;
            }
            if (decreaseBtn) {
                decreaseBtn.disabled = currentVotes <= 0;
            }
        });
    }

    setLoading(card, isLoading) {
        const buttons = card.querySelectorAll('button');
        buttons.forEach(button => {
            button.disabled = isLoading;
            if (isLoading) {
                button.dataset.originalContent = button.innerHTML;
                button.innerHTML = '<i class="fas fa-spinner fa-spin"></i>';
            } else if (button.dataset.originalContent) {
                button.innerHTML = button.dataset.originalContent;
            }
        });
    }

    showError(message) {
        const errorDiv = document.createElement('div');
        errorDiv.className = 'alert alert-danger alert-dismissible fade show position-fixed bottom-0 end-0 m-3';
        errorDiv.innerHTML = `
            ${this.escapeHtml(message)}
            <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        `;
        document.body.appendChild(errorDiv);
        setTimeout(() => errorDiv.remove(), 3000);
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
    new VoteManager();
});