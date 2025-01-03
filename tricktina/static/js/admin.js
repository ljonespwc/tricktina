class AdminManager {
    constructor() {
        this.initializeElements();
        this.bindEvents();
        this.initializeTooltips();
    }

    initializeElements() {
        // Forms
        this.createChallengeForm = document.getElementById('createChallengeForm');
        
        // Date picker - set minimum to today
        this.publishDateInput = document.getElementById('publish_date');
        if (this.publishDateInput) {
            const today = new Date().toISOString().split('T')[0];
            this.publishDateInput.min = today;
            this.publishDateInput.value = today;
        }

        // Loading states
        this.loadingStates = new Map();
    }

    bindEvents() {
        // Challenge creation
        if (this.createChallengeForm) {
            this.createChallengeForm.addEventListener('submit', (e) => this.handleChallengeCreate(e));
        }

        // Regenerate buttons
        document.querySelectorAll('form[data-regenerate-form]').forEach(form => {
            form.addEventListener('submit', (e) => this.handleRegenerate(e));
        });

        // Delete subject buttons
        document.querySelectorAll('.delete-subject').forEach(button => {
            button.addEventListener('click', (e) => this.handleDeleteSubject(e));
        });

        // Challenge deletion
        document.querySelectorAll('.delete-challenge').forEach(button => {
            button.addEventListener('click', (e) => this.handleChallengeDelete(e));
        });
    
        // Private Challenge deletion
        document.querySelectorAll('.delete-private-challenge').forEach(button => {
            button.addEventListener('click', (e) => this.handlePrivateChallengeDelete(e));
        });

        // Publish buttons
        document.querySelectorAll('form[data-publish-form]').forEach(form => {
            form.addEventListener('submit', (e) => this.handlePublish(e));
        });

        // Tab switching - store active tab
        document.querySelectorAll('[data-bs-toggle="tab"]').forEach(tab => {
            tab.addEventListener('shown.bs.tab', (e) => {
                localStorage.setItem('lastActiveTab', e.target.getAttribute('data-bs-target'));
            });
        });

        // Restore last active tab
        const lastTab = localStorage.getItem('lastActiveTab');
        if (lastTab) {
            const tab = document.querySelector(`[data-bs-target="${lastTab}"]`);
            if (tab) {
                new bootstrap.Tab(tab).show();
            }
        }
    }

    async handleChallengeCreate(e) {
        e.preventDefault();
        const form = e.target;
        const submitButton = form.querySelector('button[type="submit"]');

        try {
            // Show loading state
            this.setLoading(submitButton, true);

            const formData = new FormData(form);
            const response = await fetch(form.action, {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                const data = await response.json();
                throw new Error(data.error || 'Failed to create challenge');
            }

            // Success - reload page to show new challenge
            location.reload();

        } catch (error) {
            console.error('Error creating challenge:', error);
            this.showError(error.message || 'Failed to create challenge');
            this.setLoading(submitButton, false);
        }
    }

    async handleRegenerate(e) {
        e.preventDefault();
        const form = e.target;
        const submitButton = form.querySelector('button[type="submit"]');

        try {
            // Show loading state
            this.setLoading(submitButton, true);

            const formData = new FormData(form);
            const response = await fetch(form.action, {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                const data = await response.json();
                throw new Error(data.error || 'Failed to regenerate questions');
            }

            // Success - reload page to show new questions
            location.reload();

        } catch (error) {
            console.error('Error regenerating questions:', error);
            this.showError(error.message || 'Failed to regenerate questions');
            this.setLoading(submitButton, false);
        }
    }

    async handlePublish(e) {
        e.preventDefault();
        const form = e.target;
        const submitButton = form.querySelector('button[type="submit"]');

        if (!confirm('Are you sure you want to publish this challenge? This cannot be undone.')) {
            return;
        }

        try {
            // Show loading state
            this.setLoading(submitButton, true);

            const response = await fetch(form.action, {
                method: 'POST'
            });

            if (!response.ok) {
                const data = await response.json();
                throw new Error(data.error || 'Failed to publish challenge');
            }

            // Success - reload page to show updated status
            location.reload();

        } catch (error) {
            console.error('Error publishing challenge:', error);
            this.showError(error.message || 'Failed to publish challenge');
            this.setLoading(submitButton, false);
        }
    }

    async handleDeleteSubject(e) {
        const button = e.currentTarget;
        const subjectId = button.dataset.subjectId;
        const subjectName = button.dataset.subjectName;

        console.log(`Attempting to delete subject: ${subjectName} (ID: ${subjectId})`);
        
        if (!confirm(`Are you sure you want to delete the subject "${subjectName}"?\n\nThis will permanently delete:\n- All challenges using this subject\n- All games and categories\n- All game sessions and attempts\n\nThis action cannot be undone.`)) {
            return;
        }

        try {
            // Show loading state
            this.setLoading(button, true);

            const response = await fetch(`/admin/subject/${subjectId}`, {
                method: 'DELETE',
                headers: {
                    'X-Requested-With': 'XMLHttpRequest'
                }
            });

            const data = await response.json();
            
            if (!response.ok) {
                throw new Error(data.error || 'Failed to delete subject');
            }

            // Remove the table row with animation
            const row = button.closest('tr');
            row.style.transition = 'opacity 0.5s';
            row.style.opacity = '0';
            setTimeout(() => row.remove(), 500);

            // Show success message
            this.showSuccess(`Subject "${subjectName}" deleted successfully`);

        } catch (error) {
            console.error('Error deleting subject:', error);
            this.showError(error.message || 'Failed to delete subject');
            this.setLoading(button, false);
        }
    }

    async handleChallengeDelete(e) {
        const button = e.currentTarget;
        const challengeId = button.dataset.challengeId;
        const challengeName = button.dataset.challengeName;

        console.log(`Attempting to delete challenge: ${challengeName} (ID: ${challengeId})`);
        
        if (!confirm(`Are you sure you want to delete this challenge for "${challengeName}"?\n\nThis will permanently delete:\n- All games and categories\n- All associated data\n\nThis action cannot be undone.`)) {
            return;
        }

        try {
            // Show loading state
            this.setLoading(button, true);

            const response = await fetch(`/admin/challenge/${challengeId}`, {
                method: 'DELETE',
                headers: {
                    'X-Requested-With': 'XMLHttpRequest'
                }
            });

            const data = await response.json();
            
            if (!response.ok) {
                throw new Error(data.error || 'Failed to delete challenge');
            }

            // Remove the challenge card with animation
            const challengeCard = button.closest('.challenge-card');
            challengeCard.style.transition = 'opacity 0.5s';
            challengeCard.style.opacity = '0';
            setTimeout(() => challengeCard.remove(), 500);

            // Show success message
            this.showSuccess(`Challenge "${challengeName}" deleted successfully`);

        } catch (error) {
            console.error('Error deleting challenge:', error);
            this.showError(error.message || 'Failed to delete challenge');
            this.setLoading(button, false);
        }
    }

    async handlePrivateChallengeDelete(e) {
        const button = e.currentTarget;
        const challengeId = button.dataset.challengeId;
        const challengeName = button.dataset.challengeName;

        console.log(`Attempting to delete private challenge: ${challengeName} (ID: ${challengeId})`);
        
        if (!confirm(`Are you sure you want to delete this private challenge for "${challengeName}"?\n\nThis will permanently delete:\n- All games and progress\n- All player attempts and sessions\n\nThis action cannot be undone.`)) {
            return;
        }

        try {
            // Show loading state
            this.setLoading(button, true);

            const response = await fetch(`/admin/private-challenge/${challengeId}`, {
                method: 'DELETE',
                headers: {
                    'X-Requested-With': 'XMLHttpRequest'
                }
            });

            const data = await response.json();
            
            if (!response.ok) {
                throw new Error(data.error || 'Failed to delete private challenge');
            }

            // Remove the challenge card with animation
            const challengeCard = button.closest('.challenge-card');
            challengeCard.style.transition = 'opacity 0.5s';
            challengeCard.style.opacity = '0';
            setTimeout(() => challengeCard.remove(), 500);

            // Show success message
            this.showSuccess(`Private challenge "${challengeName}" deleted successfully`);

        } catch (error) {
            console.error('Error deleting private challenge:', error);
            this.showError(error.message || 'Failed to delete private challenge');
            this.setLoading(button, false);
        }
    }

    showSuccess(message) {
        const successDiv = document.createElement('div');
        successDiv.className = 'alert alert-success alert-dismissible fade show';
        successDiv.innerHTML = `
            ${this.escapeHtml(message)}
            <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        `;

        const container = document.querySelector('.container');
        container.insertBefore(successDiv, container.firstChild);

        // Auto-dismiss after 5 seconds
        setTimeout(() => {
            successDiv.remove();
        }, 5000);
    }

    setLoading(element, isLoading) {
        if (!element) return;

        const originalContent = element.innerHTML;
        this.loadingStates.set(element, originalContent);

        if (isLoading) {
            element.disabled = true;
            element.innerHTML = `
                <span class="spinner-border spinner-border-sm" role="status" aria-hidden="true"></span>
                Loading...
            `;
        } else {
            element.disabled = false;
            element.innerHTML = this.loadingStates.get(element);
            this.loadingStates.delete(element);
        }
    }

    showError(message) {
        const errorDiv = document.createElement('div');
        errorDiv.className = 'alert alert-danger alert-dismissible fade show';
        errorDiv.innerHTML = `
            ${this.escapeHtml(message)}
            <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        `;

        const container = document.querySelector('.container');
        container.insertBefore(errorDiv, container.firstChild);

        // Auto-dismiss after 5 seconds
        setTimeout(() => {
            errorDiv.remove();
        }, 5000);
    }

    initializeTooltips() {
        const tooltips = document.querySelectorAll('[data-bs-toggle="tooltip"]');
        tooltips.forEach(tooltip => {
            new bootstrap.Tooltip(tooltip);
        });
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
    new AdminManager();
});