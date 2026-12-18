@echo off
echo ========================================
echo  Opening Diagram Viewer...
echo ========================================
echo.
echo The diagram viewer will open in your default browser.
echo.
echo Instructions:
echo 1. Right-click on any diagram
echo 2. Select "Save image as..."
echo 3. Save to the 'images' folder
echo.
echo Press any key to open...
pause > nul

start "" "view_diagrams.html"

echo.
echo ========================================
echo  Diagram viewer opened!
echo ========================================
echo.
echo Save your images to: images\
echo.
pause
