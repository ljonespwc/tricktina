class AdminManager {
    constructor() {
        this.initializeElements();
        this.bindEvents();
        this.initializeTooltips();
        this.frameworkData = null;
        this.currentStep = 'framework';
    }

    initializeElements() {
        // Forms
        this.createChallengeForm = document.getElementById('createChallengeForm');
        this.votableChallengeForm = document.getElementById('addVotableChallengeForm');
        this.votableChallengesList = document.getElementById('votableChallengesList');
        
        // Date picker - set minimum to today
        this.publishDateInput = document.getElementById('publish_date');
        if (this.publishDateInput) {
            const today = new Date().toISOString().split('T')[0];
            this.publishDateInput.min = today;
            this.publishDateInput.value = today;
        }

        // Loading states
        this.loadingStates = new Map();

        this.frameworkForm = document.getElementById('frameworkForm');
        this.frameworkReviewForm = document.getElementById('frameworkReviewForm');
        this.loadingState = document.getElementById('loadingState');
        this.loadingMessage = document.getElementById('loadingMessage');
        this.progressBar = document.querySelector('.progress-bar');
        this.stepFramework = document.getElementById('stepFramework');
        this.stepQuestions = document.getElementById('stepQuestions');
    }

    bindEvents() {
        // Challenge creation
        if (this.frameworkForm) {
            this.frameworkForm.addEventListener('submit', (e) => this.handleFrameworkGenerate(e));
        }

        // Votable challenge entry
        if (this.votableChallengeForm) {
            this.votableChallengeForm.addEventListener('submit', (e) => this.handleAddVotableChallenge(e));
        }

        // Answer edit forms
        document.querySelectorAll('.category-edit-form').forEach(form => {
            form.addEventListener('submit', (e) => this.handleCategoryEdit(e));
        });

        // Handler for copy Q&A buttons
        document.querySelectorAll('.copy-qa-button').forEach(button => {
            button.addEventListener('click', (e) => this.handleCopyQA(e));
            // Initialize tooltip
            new bootstrap.Tooltip(button);
        });

        // Regenerate buttons
        document.querySelectorAll('form[data-regenerate-form]').forEach(form => {
            form.addEventListener('submit', (e) => this.handleRegenerate(e));
        });

        // Regular challenge delete
        document.querySelectorAll('.delete-challenge').forEach(button => {
            button.addEventListener('click', (e) => this.handleChallengeDelete(e));
        });

        // Votable challenge delete
        document.querySelectorAll('.delete-votable-challenge').forEach(button => {
            button.addEventListener('click', (e) => this.handleVotableChallengeDelete(e));
        });
    
        // Private Challenge deletion
        document.querySelectorAll('.delete-private-challenge').forEach(button => {
            button.addEventListener('click', (e) => this.handlePrivateChallengeDelete(e));
        });

        // Delete subject buttons
        document.querySelectorAll('.delete-subject').forEach(button => {
            button.addEventListener('click', (e) => this.handleDeleteSubject(e));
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

        // Add notification form binding
        const notificationForm = document.getElementById('notificationForm');
        if (notificationForm) {
            notificationForm.addEventListener('submit', (e) => this.handleSendNotification(e));
            this.updateSubscriberCount();  // Initial count
        }

        const generatePreviewBtn = document.getElementById('generatePreviewBtn');
        if (generatePreviewBtn) {
            generatePreviewBtn.addEventListener('click', () => this.handleGeneratePreview());
        }

        if (this.frameworkReviewForm) {
            this.frameworkReviewForm.addEventListener('submit', (e) => this.handleQuestionGenerate(e));
        }

        const editFrameworkBtn = document.getElementById('editFrameworkBtn');
        if (editFrameworkBtn) {
            editFrameworkBtn.addEventListener('click', () => this.moveToStep('framework'));
        }

        // Restore last active tab
        const lastTab = localStorage.getItem('lastActiveTab');
        if (lastTab) {
            const tab = document.querySelector(`[data-bs-target="${lastTab}"]`);
            if (tab) {
                new bootstrap.Tab(tab).show();
            }
        }
    }

    async handleCopyQA(e) {
        const button = e.currentTarget;
        const challengeId = button.dataset.challengeId;
        
        try {
            // Get all questions and answers for this challenge
            const response = await fetch(`/admin/challenge/${challengeId}/qa`);
            const data = await response.json();
            
            if (!response.ok) {
                throw new Error(data.error || 'Failed to get Q&As');
            }

            // Format the text
            let copyText = '';
            ['easy', 'medium', 'hard'].forEach(difficulty => {
                copyText += `\n${difficulty.toUpperCase()} DIFFICULTY:\n\n`;
                data[difficulty].forEach(qa => {
                    copyText += `Question: ${qa.question}\n`;
                    copyText += `Correct Answer: ${qa.answer}\n\n`;
                });
            });

            await navigator.clipboard.writeText(copyText.trim());
            
            // Visual feedback
            const originalContent = button.innerHTML;
            button.classList.add('btn-copy-success');
            button.innerHTML = '<i class="fas fa-check"></i>';
            
            confetti({
                particleCount: 30,
                spread: 40,
                origin: { y: 0.5 },
                zIndex: 2000
            });

            setTimeout(() => {
                button.classList.remove('btn-copy-success');
                button.innerHTML = originalContent;
            }, 2000);

            // Update tooltip
            const tooltip = bootstrap.Tooltip.getInstance(button);
            if (tooltip) {
                tooltip.setContent({ '.tooltip-inner': 'Copied!' });
                setTimeout(() => {
                    tooltip.setContent({ '.tooltip-inner': 'Copy Q&As to clipboard' });
                }, 2000);
            }

        } catch (error) {
            console.error('Error copying Q&As:', error);
            this.showError('Failed to copy Q&As');
        }
    }

    async handleCategoryEdit(e) {
        e.preventDefault();
        const form = e.target;
        const categoryId = form.dataset.categoryId;
        const submitButton = form.querySelector('button[type="submit"]');

        // Check for empty fields
        const formData = new FormData(form);
        for (let [key, value] of formData.entries()) {
            if (!value.trim()) {
                this.showError('All fields are required');
                return;
            }
        }

        try {
            this.setLoading(submitButton, true);
            
            // Get the correct answer
            const correctAnswer = formData.get('correct_answer').trim();
            
            // Get all incorrect answers
            const incorrectAnswers = [];
            for (let i = 0; i < 5; i++) {
                const answer = formData.get(`incorrect_answer_${i}`);
                if (answer) {
                    incorrectAnswers.push(answer.trim());
                }
            }

            const response = await fetch(`/admin/category/${categoryId}/update`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    name: formData.get('category_name').trim(),
                    question: formData.get('question').trim(),
                    answer: correctAnswer,
                    hint: formData.get('hint').trim(),
                    answer_choices: incorrectAnswers
                })
            });

            const data = await response.json();
            if (!response.ok) {
                throw new Error(data.error || 'Failed to update category');
            }

            this.showSuccess(data.message || 'Category updated successfully!', form);

        } catch (error) {
            this.showError(error.message || 'Failed to update category', form);
        } finally {
            this.setLoading(submitButton, false);
            submitButton.disabled = false;
            submitButton.innerHTML = '<i class="fas fa-save me-1"></i>Save Changes';
        }
    }

    async handleAddVotableChallenge(e) {
        e.preventDefault();
        const form = e.target;
        const submitButton = form.querySelector('button[type="submit"]');

        try {
            this.setLoading(submitButton, true);

            const formData = new FormData(form);
            const response = await fetch('/votes/admin/add', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    title: formData.get('title'),
                    description: formData.get('description')
                })
            });

            if (!response.ok) {
                const data = await response.json();
                throw new Error(data.error || 'Failed to add votable challenge');
            }

            // Success
            form.reset();
            this.showSuccess('Challenge added to voting pool!');
            
            // Reload to show updated list
            location.reload();

        } catch (error) {
            console.error('Error adding votable challenge:', error);
            this.showError(error.message || 'Failed to add votable challenge');
        } finally {
            this.setLoading(submitButton, false);
        }
    }

    async handleVotableChallengeDelete(e) {
        const button = e.currentTarget;
        const challengeId = button.dataset.challengeId;
        const challengeTitle = button.dataset.challengeTitle;

        if (!confirm(`Delete "${challengeTitle}" from the voting pool?\n\nThis will also remove all votes for this challenge.`)) {
            return;
        }

        try {
            this.setLoading(button, true);

            const response = await fetch(`/votes/admin/delete/${challengeId}`, {
                method: 'DELETE',
                headers: {
                    'X-Requested-With': 'XMLHttpRequest'
                }
            });

            if (!response.ok) {
                const data = await response.json();
                throw new Error(data.error || 'Failed to delete challenge');
            }

            // Remove the table row with animation
            const row = button.closest('tr');
            row.style.transition = 'opacity 0.5s';
            row.style.opacity = '0';
            setTimeout(() => row.remove(), 500);

            this.showSuccess('Challenge deleted from voting pool');

        } catch (error) {
            console.error('Error deleting votable challenge:', error);
            this.showError(error.message || 'Failed to delete challenge');
            this.setLoading(button, false);
        }
    }

    async handleGeneratePreview() {
        const button = document.getElementById('generatePreviewBtn');
        const descriptionElement = document.getElementById('challengeDescription');
        
        try {
            this.setLoading(button, true);
            
            const response = await fetch('/admin/generate-preview', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                }
            });

            const data = await response.json();
            if (!response.ok) {
                throw new Error(data.error || 'Failed to generate preview');
            }

            descriptionElement.value = data.description;
            
        } catch (error) {
            console.error('Error generating preview:', error);
            this.showError(error.message || 'Failed to generate preview');
        } finally {
            this.setLoading(button, false);
            button.disabled = false;  // Ensure button is re-enabled
            button.innerHTML = '<i class="fas fa-wand-magic-sparkles me-1"></i>Generate Preview';  // Reset button content
        }
    }

    async updateSubscriberCount() {
        try {
            const response = await fetch('/admin/subscriber-count');
            const data = await response.json();
            const countElement = document.getElementById('subscriberCount');
            if (countElement) {
                countElement.textContent = `${data.count} subscribers`;
            }
        } catch (error) {
            console.error('Error fetching subscriber count:', error);
        }
    }

    async handleSendNotification(e) {
        e.preventDefault();
        const button = document.getElementById('sendNotificationBtn');
        const description = document.getElementById('challengeDescription').value.trim();
        
        if (!description) {
            this.showError('Please generate or enter a challenge description first');
            return;
        }

        // Add confirmation dialog
        if (!confirm('Are you sure you want to send challenge notifications to all users?')) {
            return;
        }
        
        try {
            this.setLoading(button, true);
            
            const response = await fetch('/admin/send-challenge-notification', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    description: description
                })
            });

            const data = await response.json();
            if (!response.ok) {
                throw new Error(data.error || 'Failed to send notifications');
            }

            this.showSuccess(`Challenge notifications sent to ${data.sent_count} players!`);
            this.updateSubscriberCount();
            
        } catch (error) {
            console.error('Error sending notifications:', error);
            this.showError(error.message || 'Failed to send notifications');
        } finally {
            this.setLoading(button, false);
            button.disabled = false;
            button.innerHTML = '<i class="fas fa-paper-plane me-2"></i>Send Challenge Notification';
        }
    }

    async handleFrameworkGenerate(e) {
        e.preventDefault();
        const form = e.target;
        const submitButton = form.querySelector('button[type="submit"]');

        try {
            this.setFrameworkLoading(true, 'Generating framework...');
            
            const formData = new FormData(form);
            const response = await fetch('/admin/challenge/framework', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    title: formData.get('challenge_title'),
                    description: formData.get('challenge_description'),
                    publish_date: formData.get('publish_date')
                })
            });

            if (!response.ok) {
                throw new Error('Failed to generate framework');
            }

            const data = await response.json();
            this.frameworkData = data.framework;
            
            this.displayFramework(this.frameworkData);
            this.moveToStep('review');

        } catch (error) {
            console.error('Error generating framework:', error);
            this.showError(error.message || 'Failed to generate framework');
        } finally {
            this.setFrameworkLoading(false);
        }
    }

    async handleQuestionGenerate(e) {
        e.preventDefault();
        
        try {
            const difficulties = ['easy', 'medium', 'hard'];
            
            // Generate questions for each difficulty sequentially
            for (const difficulty of difficulties) {
                this.setFrameworkLoading(true, `Generating ${difficulty} difficulty questions...`);
                
                const response = await fetch(`/admin/challenge/questions/${difficulty}`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    }
                });

                if (!response.ok) {
                    throw new Error(`Failed to generate ${difficulty} questions`);
                }

                const data = await response.json();
                if (!data.success) {
                    throw new Error(data.error || `Failed to generate ${difficulty} questions`);
                }
            }

            // All questions generated, create the challenge
            this.setFrameworkLoading(true, 'Creating challenge...');
            const finalResponse = await fetch('/admin/challenge', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                }
            });

            if (!finalResponse.ok) {
                throw new Error('Failed to create challenge');
            }

            // Success - reload page to show new challenge
            location.reload();

        } catch (error) {
            console.error('Error generating questions:', error);
            this.showError(error.message || 'Failed to generate questions');
        } finally {
            this.setFrameworkLoading(false);
        }
    }

    displayFramework(framework) {
        ['easy', 'medium', 'hard'].forEach(difficulty => {
            const content = document.querySelector(`#${difficulty}Framework .framework-content`);
            if (content && framework[difficulty]) {
                content.innerHTML = `
                    <dl>
                        <dt>Focus</dt>
                        <dd>${this.escapeHtml(framework[difficulty].focus || '')}</dd>
                        
                        <dt>Knowledge Level</dt>
                        <dd>${this.escapeHtml(framework[difficulty].knowledge || '')}</dd>
                        
                        <dt>Complexity</dt>
                        <dd>${this.escapeHtml(framework[difficulty].complexity || '')}</dd>
                        
                        <dt>Learning Value</dt>
                        <dd>${this.escapeHtml(framework[difficulty].learning || '')}</dd>
                        
                        <dt>Engagement Strategy</dt>
                        <dd>${this.escapeHtml(framework[difficulty].engagement || '')}</dd>
                    </dl>
                `;
            }
        });
    }

    moveToStep(step) {
        this.currentStep = step;
        
        // Update visibility
        this.frameworkForm.classList.toggle('d-none', step !== 'framework');
        this.frameworkReviewForm.classList.toggle('d-none', step !== 'review');
        
        // Update progress bar
        this.progressBar.style.width = step === 'framework' ? '0%' : '100%';
        
        // Update step indicators
        this.stepFramework.classList.toggle('active', step === 'framework');
        this.stepQuestions.classList.toggle('active', step === 'review');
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

    showSuccess(message, form = null) {
        const successDiv = document.createElement('div');
        successDiv.className = 'alert alert-success alert-dismissible fade show';
        successDiv.innerHTML = `
            ${this.escapeHtml(message)}
            <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        `;

        // If a form is provided (for category edits), insert before the form
        // Otherwise fall back to the container
        const targetElement = form || document.querySelector('.container');
        targetElement.parentNode.insertBefore(successDiv, targetElement);

        setTimeout(() => {
            successDiv.remove();
        }, 5000);
    }

    showError(message, form = null) {
        const errorDiv = document.createElement('div');
        errorDiv.className = 'alert alert-danger alert-dismissible fade show';
        errorDiv.innerHTML = `
            ${this.escapeHtml(message)}
            <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        `;

        // If a form is provided (for category edits), insert before the form
        // Otherwise fall back to the container
        const targetElement = form || document.querySelector('.container');
        targetElement.parentNode.insertBefore(errorDiv, targetElement);

        setTimeout(() => {
            errorDiv.remove();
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

    setFrameworkLoading(isLoading, message = '') {
        this.loadingState.classList.toggle('d-none', !isLoading);
        this.frameworkForm.classList.toggle('d-none', isLoading);
        this.frameworkReviewForm.classList.toggle('d-none', isLoading);
        
        if (message) {
            this.loadingMessage.textContent = message;
        }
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