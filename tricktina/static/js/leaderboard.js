export class LeaderboardManager {
    constructor(containerId, gameId = null, pollInterval = 60000) {
        this.container = document.getElementById(containerId);
        this.gameId = gameId;  // Optional game ID for game-specific leaderboards
        this.pollInterval = pollInterval;
        this.currentData = null;
        this.intervalId = null;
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
            const endpoint = this.gameId 
                ? `/game/${this.gameId}/leaderboard`
                : '/leaderboard';
                
            const response = await fetch(endpoint);
            const newData = await response.json();
            
            // Only update if data has changed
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
            <div class="leaderboard-item d-flex justify-content-between align-items-center">
                <div class="d-flex align-items-center gap-3">
                    <span class="fw-bold text-muted">#${player.rank}</span>
                    <div class="d-flex align-items-center gap-2">
                        ${player.profile_pic ? 
                            `<img src="${player.profile_pic}" class="rounded-circle" width="24" height="24" alt="">` :
                            `<i class="fas fa-user-circle text-muted"></i>`
                        }
                        <span class="fw-medium">${player.name}</span>
                    </div>
                </div>
                <div class="text-end">
                    <span class="fw-bold text-purple">${player.points} points</span>
                    ${this.gameId ? `
                        <br>
                        <small class="text-muted">
                            ${this.formatCompletionTime(player.completed_at)}
                        </small>
                    ` : ''}
                </div>
            </div>
        `).join('');

        this.container.innerHTML = leaderboardHTML;
    }

    formatCompletionTime(timestamp) {
        if (!timestamp) return '';
        const date = new Date(timestamp);
        return date.toLocaleDateString() + ' ' + date.toLocaleTimeString();
    }
}