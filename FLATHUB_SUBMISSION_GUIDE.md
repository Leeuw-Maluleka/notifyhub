# Flathub Submission Guide for NotifyHub

## Method 1: Direct Repository Creation (Recommended)

### Step 1: Join Flathub Organization
1. Go to https://github.com/flathub
2. Click "Join" or request to join the organization
3. Wait for approval (usually quick)

### Step 2: Create Repository
1. Once you're a member, go to https://github.com/flathub
2. Click "New repository"
3. Name: `org.example.NotifyHub`
4. Description: "A modern GNOME application for managing system notifications and background processes"
5. Make it **Public**
6. **Don't** initialize with README, .gitignore, or license

### Step 3: Upload Files
1. Go to your new repository: https://github.com/flathub/org.example.NotifyHub
2. Click "uploading an existing file"
3. Upload the file: `flathub-submission/org.example.NotifyHub.json`
4. Rename it to just `org.example.NotifyHub.json` (remove the folder path)
5. Commit with message: "Initial manifest for NotifyHub"

### Step 4: Add Screenshots
1. Take screenshots of your app running
2. Add them to the repository
3. Update the README with screenshot links

## Method 2: Pull Request to Flathub (Alternative)

If you can't join the organization immediately:

### Step 1: Fork Flathub
1. Go to https://github.com/flathub/flathub
2. Click "Fork" in the top right
3. This creates a copy in your account

### Step 2: Create Branch
1. In your forked repository, create a new branch: `org.example.NotifyHub`
2. Create a new folder: `org.example.NotifyHub/`
3. Add the manifest file: `org.example.NotifyHub.json`

### Step 3: Submit Pull Request
1. Create a pull request from your branch to flathub/flathub
2. Title: "Add NotifyHub - GNOME notification manager"
3. Description: Include the README content

## What Happens Next

1. **Review Process**: Flathub maintainers will review your submission
2. **Testing**: They'll test the Flatpak build
3. **Approval**: Once approved, your app goes live on Flathub
4. **Users Install**: `flatpak install flathub org.example.NotifyHub`

## Files You Need

- ✅ `org.example.NotifyHub.json` - Flatpak manifest
- ✅ Screenshots - App interface screenshots
- ✅ README.md - App description and links

## Timeline

- **Review**: 1-7 days typically
- **Live on Flathub**: Once approved
- **User Installation**: Immediately after going live

## Support

If you get stuck:
- Check Flathub documentation: https://docs.flathub.org/
- Ask on Flathub Discord: https://discord.gg/flathub
- GitHub issues: https://github.com/flathub/flathub/issues
