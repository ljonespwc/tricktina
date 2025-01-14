class ShareManager {
    constructor() {
        this.copyButton = document.getElementById('copyTextBtn');
        this.resultContainer = document.getElementById('resultImage');
        // Fix: Get challengeId from the correct data attribute
        const container = document.querySelector('.container[data-challenge-id]');
        this.challengeId = container ? container.dataset.challengeId : null;
        
        if (!this.challengeId) {
            console.error('No challenge ID found in container data-challenge-id attribute');
            return;
        }
        
        console.log('Challenge ID:', this.challengeId); // Debug log
        
        this.bindEvents();
        this.generateShareText();
    }

    bindEvents() {
        if (this.copyButton) {
            this.copyButton.addEventListener('click', () => this.handleCopy());
        }
    }

    async generateShareText() {
        try {
            this.setLoading(true);

            const response = await fetch(`/challenge/${this.challengeId}/share-text`);
            
            if (!response.ok) {
                const errorData = await response.json();
                throw new Error(errorData.error || 'Failed to generate share text');
            }

            const data = await response.json();
            
            // Update content with formatted text
            this.resultContainer.innerHTML = `
                <pre class="share-text text-light p-3 rounded mb-3" 
                     style="font-family: monospace; 
                            white-space: pre-wrap;
                            letter-spacing: -0.2px;
                            word-spacing: -1px;
                            line-height: 1.5;
                            text-align: left;
                            padding-left: 20px;">${data.share_text}</pre>
            `;
            
            this.shareText = data.share_text;

            // Enable social sharing buttons
            document.querySelectorAll('.btn-facebook, .btn-dark[onclick]').forEach(btn => {
                btn.disabled = false;
            });

        } catch (error) {
            console.error('Error generating share text:', error);
            this.resultContainer.innerHTML = `
                <div class="text-danger">
                    <i class="fas fa-exclamation-circle mb-2 fs-3"></i>
                    <p>Failed to generate share text: ${error.message}</p>
                </div>
            `;
        } finally {
            this.setLoading(false);
        }
    }

    async handleCopy() {
        if (!this.shareText) return;
        
        try {
            await navigator.clipboard.writeText(this.shareText);
            this.copyButton.innerHTML = '<i class="fas fa-check me-2"></i>Copied!';
            setTimeout(() => {
                this.copyButton.innerHTML = '<i class="fas fa-copy me-2"></i>Copy to Clipboard';
            }, 2000);
        } catch (err) {
            console.error('Failed to copy:', err);
            this.showError('Failed to copy to clipboard');
        }
    }

    setLoading(isLoading) {
        if (isLoading) {
            this.resultContainer.innerHTML = `
                <div class="text-center p-4">
                    <div class="spinner-border text-purple mb-3" role="status">
                        <span class="visually-hidden">Loading...</span>
                    </div>
                    <p class="mb-0">Generating your share text...</p>
                </div>
            `;
        }
        this.copyButton.disabled = isLoading;
    }

    showError(message) {
        const errorDiv = document.createElement('div');
        errorDiv.className = 'alert alert-danger';
        errorDiv.textContent = message;
        this.resultContainer.appendChild(errorDiv);
        setTimeout(() => errorDiv.remove(), 3000);
    }
}

// Initialize when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    new ShareManager();
});