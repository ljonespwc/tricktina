export class LeaderboardManager {
    constructor(containerId, gameId = null, pollInterval = 60000) {
        this.container = document.getElementById(containerId);
        this.gameId = gameId;
        this.pollInterval = pollInterval;
        this.currentData = null;
        this.intervalId = null;
        
        // MODIFY: Get both filter and span from URL
        const urlParams = new URLSearchParams(window.location.search);
        this.currentFilter = urlParams.get('filter') || 'global';
        this.currentSpan = urlParams.get('span') || '7-day';  // Changed from 'all-time'
        
        // REPLACE initializeFilters() with initializeControls()
        this.initializeControls();
    }

    initializeControls() {
        const card = this.container.closest('.card');
        
        // Filter buttons (similar to before but cleaner)
        card.querySelectorAll('[data-filter]').forEach(button => {
            button.addEventListener('click', () => {
                this.updateSelection('filter', button.dataset.filter);
            });
        });

        // Add time span buttons
        card.querySelectorAll('[data-span]').forEach(button => {
            button.addEventListener('click', () => {
                this.updateSelection('span', button.dataset.span);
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

    updateSelection(type, value) {
        const card = this.container.closest('.card');
        
        // Update active states
        card.querySelectorAll(`[data-${type}]`).forEach(btn => {
            btn.classList.remove('active');
        });
        card.querySelector(`[data-${type}="${value}"]`).classList.add('active');
        
        // Update current value
        if (type === 'filter') this.currentFilter = value;
        if (type === 'span') this.currentSpan = value;
        
        // Update URL without reload
        const url = new URL(window.location);
        url.searchParams.set(type, value);
        window.history.pushState({}, '', url);
        
        // Fetch new data
        this.fetchAndUpdate();
    }

    async fetchAndUpdate() {
        try {
            let endpoint = this.gameId 
                ? `/game/${this.gameId}/leaderboard`
                : '/leaderboard';
                
            const params = new URLSearchParams({
                filter: this.currentFilter,
                span: this.currentSpan
            });
            
            endpoint += `?${params.toString()}`;
            
            console.log('Fetching leaderboard:', endpoint);  // Debug log
                
            const response = await fetch(endpoint);
            const text = await response.text();  // Get raw response text
            
            try {
                const newData = JSON.parse(text);  // Try to parse JSON
                
                if (!response.ok) {
                    throw new Error(newData.error || 'Failed to fetch leaderboard');
                }
                
                if (this.hasDataChanged(newData)) {
                    this.currentData = newData;
                    this.updateDOM();
                }
            } catch (parseError) {
                console.error('Response parsing error:', {
                    text: text,
                    error: parseError
                });
                throw parseError;
            }
        } catch (error) {
            console.error('Error fetching leaderboard:', error);
            // Show error in leaderboard container
            if (this.container) {
                this.container.innerHTML = `
                    <div class="text-center text-muted p-4">
                        <i class="fas fa-exclamation-circle mb-2 fs-3"></i>
                        <p class="mb-0">Unable to load leaderboard</p>
                        <button class="btn btn-sm btn-outline-secondary mt-2" onclick="window.location.reload()">
                            <i class="fas fa-sync me-1"></i>Retry
                        </button>
                    </div>
                `;
            }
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