export class LeaderboardManager {
    constructor(containerId, gameId = null, pollInterval = 60000) {
        this.container = document.getElementById(containerId);
        this.gameId = gameId;
        this.pollInterval = pollInterval;
        this.currentData = null;
        this.intervalId = null;
        this.currentFilter = 'global';
        this.initializeFilters();
    }

    initializeFilters() {
        const filterButtons = this.container.closest('.card').querySelectorAll('[data-filter]');
        filterButtons.forEach(button => {
            button.addEventListener('click', () => {
                // Update active state
                filterButtons.forEach(btn => btn.classList.remove('active'));
                button.classList.add('active');
                
                // Update filter and refresh data
                this.currentFilter = button.dataset.filter;
                this.fetchAndUpdate();
            });
        });
    }

    start() {
        // Initial fetch
        this.fetchAndUpdate();
        
        // Start polling
        this.intervalId = setInterval(() => {
            this.fetchAndUpdate();
        }, this.pollInterval);
    }

    stop() {
        if (this.intervalId) {
            clearInterval(this.intervalId);
            this.intervalId = null;
        }
    }

    async fetchAndUpdate() {
        try {
            // Use game-specific endpoint if gameId is provided
            let endpoint = this.gameId 
                ? `/game/${this.gameId}/leaderboard`
                : '/leaderboard';
                
            // Add filter parameter
            endpoint += `?filter=${this.currentFilter}`;
                
            const response = await fetch(endpoint);
            const newData = await response.json();
            
            if (this.hasDataChanged(newData)) {
                this.currentData = newData;
                this.updateDOM();
            }
        } catch (error) {
            console.error('Error fetching leaderboard:', error);
        }
    }

    hasDataChanged(newData) {
        if (!this.currentData) return true;
        return JSON.stringify(newData) !== JSON.stringify(this.currentData);
    }

    updateDOM() {
        if (!this.container) return;

        if (this.currentData.length === 0) {
            this.container.innerHTML = `
                <div class="text-center text-muted p-4">
                    <i class="fas fa-trophy mb-2 fs-3"></i>
                    <p class="mb-0">No players yet!</p>
                    ${this.gameId ? '<p class="small mb-0">Be the first to complete this game!</p>' : ''}
                </div>
            `;
            return;
        }

        const leaderboardHTML = this.currentData.map(player => `
            <div class="leaderboard-item d-flex justify-content-between align-items-start py-2 ${player.rank > 20 ? 'mt-3 border-top pt-3' : ''}">
                <div class="d-flex align-items-center gap-3">
                    <span class="fw-bold text-muted">#${player.rank}</span>
                    <div>
                        <div class="d-flex align-items-center gap-2">
                            ${player.profile_pic ? 
                                `<img src="${player.profile_pic}" class="rounded-circle" width="24" height="24" alt="">` :
                                `<i class="fas fa-user-circle text-muted"></i>`
                            }
                            <span class="fw-medium">
                                ${player.name}
                                ${player.is_current_user ? '<span class="badge bg-purple ms-1">You</span>' : ''}
                            </span>
                        </div>
                        ${player.completed_at ? `
                            <div class="text-muted small mt-1">
                                ${this.formatCompletionTime(player.completed_at)}
                            </div>
                        ` : ''}
                    </div>
                </div>
                <span class="fw-bold text-purple">
                    ${player.points} points
                </span>
            </div>
        `).join('');

        this.container.innerHTML = leaderboardHTML;
    }

    formatCompletionTime(timestamp) {
        if (!timestamp) return '';
        
        const date = new Date(timestamp);
        return date.toLocaleDateString('en-US', {
            year: 'numeric',
            month: 'long',
            day: 'numeric',
            hour: 'numeric',
            minute: 'numeric'
        });
    }
}