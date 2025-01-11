export class TinaChat {
    constructor() {
        this.bubble = document.getElementById('tinaChatBubble');
        this.message = document.getElementById('tinaMessage');
        this.queue = [];
        this.isShowing = false;
    }

    async showMessage(message, duration = 4000) {
        // Add to queue
        this.queue.push({ message, duration });
        
        // If not showing anything, start processing queue
        if (!this.isShowing) {
            this.processQueue();
        }
    }

    async processQueue() {
        while (this.queue.length > 0) {
            this.isShowing = true;
            const { message, duration } = this.queue.shift();
            
            // Show message
            this.message.textContent = message;
            this.bubble.classList.add('show');
            
            // Wait for duration
            await new Promise(resolve => setTimeout(resolve, duration));
            
            // Hide message
            this.bubble.classList.remove('show');
            
            // Small delay between messages
            await new Promise(resolve => setTimeout(resolve, 300));
        }
        this.isShowing = false;
    }

    // Convenience methods for different types of messages
    async showAttemptFeedback(attemptData) {
        const response = await fetch('/tina/feedback/attempt', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(attemptData)
        });
        const data = await response.json();
        this.showMessage(data.message);
    }

    async showLevelTransition(levelData) {
        const response = await fetch('/tina/feedback/level', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(levelData)
        });
        const data = await response.json();
        this.showMessage(data.message);
    }

    async showTimeComment(timeData) {
        const response = await fetch('/tina/feedback/time', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(timeData)
        });
        const data = await response.json();
        this.showMessage(data.message);
    }
}