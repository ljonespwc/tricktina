export class TinaChat {
    constructor() {
        this.bubble = document.getElementById('tinaChatBubble');
        this.message = document.getElementById('tinaMessage');
    }

    async showMessage(data) {
        try {
            const response = await fetch(`/tina/feedback/${data.type}`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(data)
            });
            
            const result = await response.json();
            
            // Show message
            this.message.textContent = result.message;
            this.bubble.classList.add('show');
            
            // Hide after 10 seconds
            setTimeout(() => {
                this.bubble.classList.remove('show');
            }, 20000);
        } catch (error) {
            console.error('Error showing Tina message:', error);
        }
    }
}