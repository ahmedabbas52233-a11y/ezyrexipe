# Creates the GitHub repository and pushes this project. Run from the project folder in PowerShell:
#   .\scripts\publish_github.ps1
# Needs git, and the GitHub CLI (https://cli.github.com) signed in with: gh auth login
$ErrorActionPreference = "Stop"
$repo = "ezyrexipe"
$description = "Find something to cook: dishes from around the world, pantry matching, cook mode, meal planner and shopping list. Accessible FastAPI + PWA app on TheMealDB."
$topics = "recipes,themealdb,fastapi,python,pwa,accessibility,a11y,meal-planner,vanilla-js"

if (-not (Get-Command gh -ErrorAction SilentlyContinue)) { throw "Install the GitHub CLI first: https://cli.github.com, then run 'gh auth login'." }
gh auth status | Out-Null

if (-not (Test-Path .git)) { git init -b main | Out-Null }
git add .
git commit -m "Initial commit: Ezyrexipe 1.0.0" 2>$null
gh repo create $repo --public --description $description --source . --remote origin --push
gh repo edit --add-topic $topics
Write-Host "Done: " (gh repo view --json url -q .url)
