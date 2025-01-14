class ProfileManager {
    constructor() {
        this.form = document.getElementById('profileForm');
        this.saveButton = document.getElementById('saveProfileBtn');
        this.bindEvents();
    }

    bindEvents() {
        if (this.form) {
            this.form.addEventListener('submit', (e) => this.handleProfileUpdate(e));
        }
    }

    async handleProfileUpdate(e) {
        e.preventDefault();
        const button = this.saveButton;
        const nameInput = document.getElementById('name');
        const name = nameInput.value.trim();  // Trim whitespace

        // Name validation
        if (!name) {
            this.showError('Name cannot be empty');
            return;
        }
        
        try {
            this.setLoading(button, true);
            
            const formData = {
                name: name,
                share_profile: document.getElementById('shareProfile').checked
            };
            
            const response = await fetch('/profile/update', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(formData)
            });

            const data = await response.json();
            if (!response.ok) {
                throw new Error(data.error || 'Failed to update profile');
            }

            this.showSuccess('Profile updated successfully!');
            
        } catch (error) {
            console.error('Error updating profile:', error);
            this.showError(error.message || 'Failed to update profile');
        } finally {
            this.setLoading(button, false);
            button.disabled = false;
            button.innerHTML = '<i class="fas fa-save me-2"></i>Save Changes';
        }
    }

    setLoading(element, isLoading) {
        if (!element) return;

        if (isLoading) {
            element.disabled = true;
            element.innerHTML = `
                <span class="spinner-border spinner-border-sm" role="status" aria-hidden="true"></span>
                Saving...
            `;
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

        setTimeout(() => {
            successDiv.remove();
        }, 5000);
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

        setTimeout(() => {
            errorDiv.remove();
        }, 5000);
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
    new ProfileManager();
});