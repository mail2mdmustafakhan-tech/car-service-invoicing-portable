# ARC Invoicing Portable

ARC Invoicing is a browser-based Windows x64 app. Open the tested Windows ZIP and extract the entire folder. Double-click **Start Invoicing.cmd**. The app opens at http://127.0.0.1:8001/ with its included Python runtime and libraries. To use it on trusted office Wi-Fi, stop the normal launcher and run **runtime/Start on Office Network.cmd**. Open the address it prints on your phone or tablet.

## Develop and push an update

1. Edit this source checkout on a Windows x64 development PC with Git and Python 3.12.
2. Double-click **Push Updates.cmd**. The script checks the destination, creates a local test environment if needed, runs the existing tests, and builds and starts a clean portable package to verify it.
3. Review the staged file list, type **PUSH**, and enter a commit message. Git pushes to this repository using your GitHub credentials.
4. Find the tested Windows ZIP in **dist/ARC-Invoicing-Windows-x64.zip**. Attach that file to a versioned GitHub release when you are ready to distribute it. The automatic GitHub source download is for development.
5. To build and test without committing, run **Push Updates.cmd -BuildOnly**.

The development environment and pinned Windows Python download live under **build/**. They are recreated on demand. End users need the release ZIP and a browser.

## Update an installation

Stop the app and back up the entire **data/** folder, including attachments and backups. Extract the new ZIP elsewhere. Replace the installed **app/** and **runtime/** directories and the two root launch/help files from the new ZIP. Keep the installed app folder path, your existing data, and your local remote access configuration. Start the app and verify recent invoices and each access link you use. Keep the previous build and the backup together if you need to roll back a database migration.

The repository and release ZIP contain source and software. Keep live databases, attachments, backups, and ngrok policy and credentials on the host laptop.
