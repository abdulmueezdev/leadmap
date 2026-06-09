#!/bin/bash
set -e

echo "========================================="
echo "   Secure Git Push Helper for LeadMap    "
echo "========================================="

echo "How would you like to push?"
echo "1) SSH (You must have SSH keys configured with GitHub)"
echo "2) HTTPS with Personal Access Token (PAT)"
read -p "Select option (1/2): " auth_choice

if [ "$auth_choice" == "1" ]; then
    CURRENT_URL=$(git config --get remote.origin.url)
    # Switch remote to SSH if it's currently HTTPS
    if [[ "$CURRENT_URL" == https://github.com/* ]]; then
        NEW_URL=$(echo $CURRENT_URL | sed -e 's|https://github.com/|git@github.com:|')
        echo "Switching remote URL from HTTPS to SSH ($NEW_URL)..."
        git remote set-url origin "$NEW_URL"
    fi
    
    echo "Pushing via SSH..."
    git push origin main
    
elif [ "$auth_choice" == "2" ]; then
    echo ""
    echo "Please provide your GitHub Username and Personal Access Token (PAT)."
    echo "Your password/token input will be hidden for security."
    read -p "GitHub Username: " gh_user
    read -s -p "GitHub PAT: " gh_token
    echo ""
    echo ""
    
    if [ -z "$gh_user" ] || [ -z "$gh_token" ]; then
        echo "Error: Username or Token cannot be empty."
        exit 1
    fi
    
    echo "Pushing securely via HTTPS..."
    # Using inline Git credential helper configuration.
    # This securely injects your credentials into the push command without saving them to your disk or cache!
    git -c credential.helper= \
        -c credential.helper="!f() { echo \"username=${gh_user}\"; echo \"password=${gh_token}\"; }; f" \
        push origin main
        
    echo "✅ Push complete. Credentials were never written to disk."
else
    echo "Invalid option. Exiting."
    exit 1
fi
