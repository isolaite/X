# Installing Node.js for Manipulai

## Problem

`npm` command is not recognized - Node.js is not installed or not in PATH.

## Solution: Install Node.js

### Option 1: Download and Install (Recommended)

1. **Download Node.js:**
   - Go to: https://nodejs.org/
   - Download the **LTS version** (Long Term Support)
   - Choose Windows Installer (.msi) for 64-bit

2. **Install:**
   - Run the downloaded installer
   - **Important:** Check "Add to PATH" during installation
   - Follow the installation wizard
   - Restart your terminal/PowerShell after installation

3. **Verify Installation:**
   ```powershell
   node --version
   npm --version
   ```
   Both commands should show version numbers.

### Option 2: Using Chocolatey (If Installed)

```powershell
choco install nodejs-lts
```

### Option 3: Using Winget (Windows 10/11)

```powershell
winget install OpenJS.NodeJS.LTS
```

## After Installation

1. **Close and reopen your terminal/PowerShell**
   - This ensures PATH is updated

2. **Verify npm works:**
   ```powershell
   npm --version
   ```

3. **Install frontend dependencies:**
   ```powershell
   cd "C:\Lenovo X1\Programming\manipulai\frontend"
   npm install
   ```

4. **Start the UI:**
   ```powershell
   npm run dev
   ```

## Troubleshooting

### Node.js installed but npm still not found

1. **Check if Node.js is installed:**
   ```powershell
   where.exe node
   ```

2. **If node is found but npm is not:**
   - Node.js installation might be incomplete
   - Reinstall Node.js and ensure "npm package manager" is selected

3. **Add to PATH manually:**
   - Find Node.js installation (usually `C:\Program Files\nodejs\`)
   - Add to System PATH:
     - Right-click "This PC" → Properties
     - Advanced System Settings → Environment Variables
     - Edit "Path" → Add Node.js folder
   - Restart terminal

### Still having issues?

- **Use full path to npm:**
  ```powershell
  "C:\Program Files\nodejs\npm.cmd" install
  ```

- **Or use npx (if node is installed):**
  ```powershell
  npx vite --version
  ```

## Quick Check Commands

```powershell
# Check if Node.js is installed
node --version

# Check if npm is installed
npm --version

# Check Node.js installation path
where.exe node

# Check npm installation path
where.exe npm
```

## Next Steps After Installation

Once Node.js is installed:

1. **Install frontend dependencies:**
   ```powershell
   cd "C:\Lenovo X1\Programming\manipulai\frontend"
   npm install
   ```

2. **Start backend (in separate terminal):**
   ```powershell
   cd "C:\Lenovo X1\Programming\manipulai\backend"
   python -m uvicorn app:app --host 0.0.0.0 --port 8080
   ```

3. **Start frontend:**
   ```powershell
   cd "C:\Lenovo X1\Programming\manipulai\frontend"
   npm run dev
   ```

4. **Open browser:** http://localhost:5173

