@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul

rem Git pull can replace this file. Run a temporary copy so cmd keeps reading
rem the same script even when the repository version changes during the pull.
if /I "%~1"=="--upload-worker" goto :upload_worker
set "UPLOAD_WORKER=%TEMP%\graph-maker-upload-%RANDOM%-%RANDOM%.bat"
copy /Y "%~f0" "%UPLOAD_WORKER%" >nul
if errorlevel 1 goto :error_worker
cmd /d /c ""%UPLOAD_WORKER%" --upload-worker "%~dp0""
set "UPLOAD_EXIT_CODE=%ERRORLEVEL%"
del /Q "%UPLOAD_WORKER%" >nul 2>&1
exit /b %UPLOAD_EXIT_CODE%

:upload_worker
cd /d "%~2" || goto :error_root

echo === Current Git status ===
git status
if errorlevel 1 goto :error_status

echo.
choice /C YN /N /M "Upload these changes to GitHub? (Y/N): "
if errorlevel 2 goto :cancelled

echo.
set "UPLOAD_BRANCH="
for /f "delims=" %%B in ('git symbolic-ref --quiet HEAD 2^>nul') do set "UPLOAD_BRANCH=%%B"
if not "%UPLOAD_BRANCH%"=="refs/heads/main" goto :error_branch

echo === Staging changes ===
git add -A
if errorlevel 1 goto :error_add

echo.
echo === Staged files ===
git --no-pager diff --cached --name-status
if errorlevel 1 goto :error_staged

git diff --cached --quiet
if errorlevel 2 goto :error_staged
if not errorlevel 1 goto :no_commit

set "COMMIT_MESSAGE="
set /p "COMMIT_MESSAGE=Commit message [Update project]: "
if not defined COMMIT_MESSAGE set "COMMIT_MESSAGE=Update project"

echo.
echo === Creating commit ===
setlocal EnableDelayedExpansion
git commit -m "!COMMIT_MESSAGE!"
if errorlevel 1 goto :error_commit
goto :pull

:no_commit
echo No staged changes. Skipping commit.

:pull
echo.
echo === Pulling origin/main with rebase ===
git pull --rebase origin main
if errorlevel 1 goto :error_pull

echo.
echo === Pushing origin/main ===
git push origin main
if errorlevel 1 goto :error_push

echo.
echo === Final Git status ===
git status
if errorlevel 1 goto :error_status
echo.
echo Upload completed successfully.
pause
exit /b 0

:cancelled
echo Upload cancelled.
pause
exit /b 0

:error_branch
echo [ERROR] Switch to main before uploading.
goto :failed

:error_root
echo [ERROR] Could not open the project folder.
goto :failed
:error_worker
echo [ERROR] Could not create a temporary upload script.
goto :failed
:error_status
echo [ERROR] git status failed.
goto :failed
:error_add
echo [ERROR] git add failed.
goto :failed
:error_staged
echo [ERROR] Could not display staged files.
goto :failed
:error_commit
echo [ERROR] git commit failed.
goto :failed
:error_pull
echo [ERROR] git pull --rebase failed. Resolve the issue before pushing.
goto :failed
:error_push
echo [ERROR] git push failed.
goto :failed

:failed
echo The upload stopped at the failed step. Review the error above.
pause
exit /b 1
