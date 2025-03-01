let deferredPrompt;

window.addEventListener('beforeinstallprompt', (e) => {
    e.preventDefault();
    deferredPrompt = e;
    
    // Show the install button
    const installButton = document.getElementById('installButton');
    if (installButton) {
        installButton.classList.remove('d-none');
        
        // Add click handler
        installButton.addEventListener('click', async () => {
            // Hide the button
            installButton.classList.add('d-none');
            
            // Show the prompt
            deferredPrompt.prompt();
            
            // Wait for user's choice
            const { outcome } = await deferredPrompt.userChoice;
            
            // Log the user's choice for analytics
            console.log(`User response to install prompt: ${outcome}`);
            
            // Clear the deferredPrompt
            deferredPrompt = null;
            
            // Show success message if installed
            if (outcome === 'accepted') {
                const successDiv = document.createElement('div');
                successDiv.className = 'alert alert-success alert-dismissible fade show';
                successDiv.innerHTML = `
                    Thanks for installing Tricky Tina! 🎉
                    <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
                `;
                document.querySelector('.container').insertBefore(successDiv, document.querySelector('.container').firstChild);
                
                // Remove success message after 5 seconds
                setTimeout(() => {
                    successDiv.remove();
                }, 5000);
            }
        });
    }
});

// Check if the app is already installed
window.addEventListener('appinstalled', (e) => {
    // Hide the install button if it's showing
    const installButton = document.getElementById('installButton');
    if (installButton) {
        installButton.classList.add('d-none');
    }
    
    // Clear the deferredPrompt
    deferredPrompt = null;
    
    // Log the installation for analytics
    console.log('Tricky Tina was installed');
});

// Check if we're running in standalone mode (already installed)
if (window.matchMedia('(display-mode: standalone)').matches || 
    window.navigator.standalone === true) {
    // Hide the install button
    const installButton = document.getElementById('installButton');
    if (installButton) {
        installButton.classList.add('d-none');
    }
}