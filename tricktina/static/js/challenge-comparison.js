class ChallengeComparison {
    constructor() {
        this.modal = document.getElementById('compareModal');
        if (this.modal) {
            this.modal.addEventListener('show.bs.modal', this.handleModalShow.bind(this));
            // Store challenge ID from the page
            const container = document.querySelector('.container[data-challenge-id]');
            this.challengeId = container?.dataset.challengeId;
            if (!this.challengeId) {
                console.error('No challenge ID found in container');
            }
        }
    }

    async handleModalShow(event) {
        const button = event.relatedTarget;
        const playerId = button.dataset.playerId;
        const playerName = button.dataset.playerName;
        
        // Update their side title
        const titleElement = document.getElementById('theirProgressTitle');
        titleElement.textContent = `${playerName}'s Progress`;
        
        // Clear previous content
        document.getElementById('yourProgress').innerHTML = '';
        document.getElementById('theirProgress').innerHTML = `
            <div class="text-center py-4">
                <div class="spinner-border text-purple" role="status">
                    <span class="visually-hidden">Loading...</span>
                </div>
            </div>
        `;
        
        try {
            const response = await fetch(`/challenge/progress/${this.challengeId}/player/${playerId}`);
            const data = await response.json();
            
            if (data.success) {
                // Render both sides
                document.getElementById('yourProgress').innerHTML = this.renderPlayerProgress(data.your_progress, false);
                document.getElementById('theirProgress').innerHTML = this.renderPlayerProgress(data.their_progress, true);
            } else {
                throw new Error(data.error);
            }
        } catch (error) {
            document.getElementById('theirProgress').innerHTML = `
                <div class="alert alert-danger">
                    Failed to load comparison data: ${error.message}
                </div>
            `;
        }
    }
    
    renderPlayerProgress(progress, showComparison = false) {
        const noHintsHtml = `
            <div class="challenge-bonus mb-3">
                ${progress.no_hints_bonus ? `
                    <div class="text-purple">
                        <i class="fas fa-lightbulb me-2"></i>No Hints Bonus: +${progress.no_hints_bonus}
                    </div>
                ` : `
                    <div class="text-muted">
                        <i class="fas fa-lightbulb me-2"></i>No Hints Bonus: --
                    </div>
                `}
            </div>
        `;

        return `
            ${noHintsHtml}
            ${this.renderDifficultySection('easy', progress.easy_session, showComparison)}
            ${this.renderDifficultySection('medium', progress.medium_session, showComparison)}
            ${this.renderDifficultySection('hard', progress.hard_session, showComparison)}
        `;
    }

    renderCategory(category, showComparison) {
        return `
            <div class="category-item d-flex justify-content-between align-items-center p-2 border-bottom">
                <div class="d-flex align-items-center">
                    ${category.is_correct ? '✅' : '❌'}
                    <span class="ms-2">${category.name}</span>
                </div>
                <div>
                    <span class="badge bg-light text-dark me-2">
                        ${category.attempts} attempt${category.attempts !== 1 ? 's' : ''}
                    </span>
                    <span class="badge bg-purple">
                        ${category.points} pts
                    </span>
                </div>
            </div>
        `;
    }
    
    renderCategoryRow(theirCat, yourCat) {
        const getStatusIcon = (cat) => {
            if (!cat) return '⚪️';
            if (cat.is_correct) return '✅';
            return cat.attempts >= 3 ? '❌' : '🔄';
        };

        const pointsComparison = this.getComparisonIcon(
            yourCat?.points || 0,
            theirCat?.points || 0
        );

        return `
            <div class="category-row p-2 border-bottom d-flex justify-content-between align-items-center">
                <div class="category-info">
                    <span class="me-2">${getStatusIcon(theirCat)}</span>
                    <span>${theirCat.name}</span>
                </div>
                <div class="category-stats">
                    <span class="badge bg-light text-dark me-2">
                        ${theirCat.attempts} attempts
                    </span>
                    <span class="badge bg-purple">
                        ${theirCat.points} pts ${pointsComparison}
                    </span>
                </div>
            </div>
        `;
    }

    getComparisonIcon(yours, theirs) {
        if (yours > theirs) return '<i class="fas fa-arrow-down text-danger ms-1" title="You scored higher"></i>';
        if (yours < theirs) return '<i class="fas fa-arrow-up text-success ms-1" title="They scored higher"></i>';
        return '<i class="fas fa-equals text-muted ms-1" title="Equal scores"></i>';
    }

    getDifficultyBadgeClass(difficulty) {
        return {
            easy: 'bg-success',
            medium: 'bg-warning',
            hard: 'bg-danger'
        }[difficulty] || 'bg-secondary';
    }

    getProgressBadgeClass(correct) {
        if (correct >= 4) return 'bg-success';
        if (correct >= 2) return 'bg-warning';
        return 'bg-danger';
    }


    renderDifficultySection(difficulty, session, showComparison) {
        if (!session) return '';

        const difficultyColors = {
            easy: 'success',
            medium: 'warning',
            hard: 'danger'
        };

        // Always render bonus container with consistent height
        const bonusesHtml = `
            <div class="bonuses mt-2" style="min-height: 48px">
                ${session.bonuses?.perfect_score ? `
                    <div class="text-success">
                        <i class="fas fa-star me-2"></i>Perfect Score: +${session.bonuses.perfect_score}
                    </div>
                ` : ''}
                ${session.bonuses?.speed ? `
                    <div class="text-info">
                        <i class="fas fa-bolt me-2"></i>Speed Bonus: +${session.bonuses.speed}
                    </div>
                ` : ''}
            </div>
        `;

        return `
            <div class="difficulty-section mb-4">
                <div class="d-flex justify-content-between align-items-center">
                    <div>
                        <span class="badge bg-${difficultyColors[difficulty]}">
                            ${difficulty.toUpperCase()}
                        </span>
                        <span class="ms-2">${session.correct_count}/5 Correct</span>
                    </div>
                    <span class="badge bg-purple">
                        ${session.total_points} points
                    </span>
                </div>
                ${bonusesHtml}
                <div class="categories-list mt-3">
                    ${session.categories.map(cat => this.renderCategory(cat, showComparison)).join('')}
                </div>
            </div>
        `;
    }
}

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    new ChallengeComparison();
});