# Live Feed Improvements

## Changes Made

### 1. Fixed Session Naming ✅
**Problem**: Session numbers were global across all classrooms.

**Solution**: 
- Session names are now per-classroom (Classroom 1 can have Session 1, Session 2, etc., and Classroom 2 can also have Session 1, Session 2, etc.)
- Session name box shows placeholder "e.g. Session 1" initially
- When classroom is selected, placeholder updates to next available number (e.g., "Session 3")
- User can type custom session name over placeholder
- If user leaves it empty, the placeholder value is used automatically
- Session naming logic: counts all sessions for the selected classroom and generates "Session N+1"

**Files Modified**: `templates/livefeed.html`

**Changes**:
- Updated `generateSessionName()` to count all sessions for the classroom
- Changed session name input to use placeholder only (no default value)
- Modified classroom selection handler to update placeholder dynamically
- Updated `startDetection()` to use placeholder if input is empty

---

### 2. Video Source Selection Reset ✅
**Problem**: Video source selection stayed on previous value even when connection failed or detection stopped.

**Solution**:
- Video source resets to "-- Select Video Source --" when:
  - Detection stops (Stop button clicked)
  - Video ends automatically (pre-recorded videos)
  - Camera setup modal closed without establishing connection
  - Video selection modal closed without selecting video
- Source status indicator also resets to "Select source"
- Video source is disabled if no classroom selected

**Files Modified**: `templates/livefeed.html`

**Changes**:
- Added `resetVideoSource()` function to reset selection and status
- Updated `stopDetection()` to call `resetVideoSource()`
- Updated `closeCameraSetupModal()` to reset if connection not established
- Updated `closeVideoSelectionModal()` to reset if no video selected
- Video ended detection already calls `stopDetection()`, so it automatically resets
- Added check to disable video source when classroom is deselected

---

### 3. Video Source Requires Classroom Selection ✅
**Problem**: Users could select video source before selecting classroom.

**Solution**:
- Video source dropdown is disabled by default
- Video source is enabled only when classroom is selected
- If user tries to change video source without classroom, shows alert
- Video source is disabled again if classroom is deselected

**Files Modified**: `templates/livefeed.html`

**Changes**:
- Added `disabled` attribute to video source select element
- Updated classroom selection handler to enable/disable video source
- Added validation in video source change handler
- Updated `resetVideoSource()` to disable if no classroom selected

---

### 4. Fixed Classroom Loading ✅
**Problem**: Classrooms not loading, showing "Loading classrooms..." forever.

**Solution**:
- Wrapped initialization in `DOMContentLoaded` event listener
- Ensures DOM is fully loaded before calling API
- Consolidated duplicate event listeners

**Files Modified**: `templates/livefeed.html`

**Changes**:
- Moved `loadUserInfo()` and `loadClassroomsForSelection()` into `DOMContentLoaded`
- Removed duplicate `DOMContentLoaded` listener
- Consolidated fullscreen exit button listener

---

## Testing Guide

### Test 1: Classroom Loading
1. Open Live Feed page
2. Verify classroom dropdown shows list of classrooms (not "Loading classrooms...")
3. Verify video source is disabled (grayed out)

### Test 2: Session Naming Per Classroom
1. Select Classroom 1
2. Verify session name placeholder shows "Session 1" (or next number)
3. Verify video source is now enabled
4. Leave session name empty and start detection
5. Verify session uses placeholder value
6. Stop detection
7. Select Classroom 1 again
8. Verify placeholder shows "Session 2"
9. Select Classroom 2
10. Verify placeholder shows "Session 1" (independent from Classroom 1)

### Test 3: Custom Session Name
1. Select classroom
2. Type custom name in session name box (e.g., "Morning Class")
3. Start detection
4. Verify session uses custom name

### Test 4: Video Source Requires Classroom
1. Open Live Feed page
2. Verify video source is disabled
3. Try to click video source dropdown
4. Verify it doesn't open (disabled)
5. Select classroom
6. Verify video source is now enabled
7. Deselect classroom (select "-- Select Classroom --")
8. Verify video source is disabled again

### Test 5: Video Source Reset on Stop
1. Select classroom and video source
2. Start detection
3. Click "Stop Detection"
4. Verify video source resets to "-- Select Video Source --"
5. Verify status shows "Select source"
6. Verify video source stays enabled (classroom still selected)

### Test 6: Video Source Reset on Modal Cancel
1. Select classroom
2. Select "Camera" from video source
3. Camera setup modal opens
4. Click "Cancel" without establishing connection
5. Verify video source resets to "-- Select Video Source --"
6. Verify video source stays enabled

### Test 7: Video Source Alert Without Classroom
1. Deselect classroom (if selected)
2. Somehow enable video source dropdown (via browser dev tools)
3. Try to select a video source
4. Verify alert shows "⚠️ Please select a classroom first"
5. Verify video source resets

---

## Technical Details

### Session Naming Logic
```javascript
// Placeholder updates dynamically based on classroom
document.getElementById("classroomSelect").addEventListener("change", async function() {
  if (selectedClassroomId) {
    const autoName = await generateSessionName(selectedClassroomId);
    sessionInput.placeholder = autoName;  // Set as placeholder, not value
    
    // Clear value so placeholder shows
    if (!sessionInput.value || sessionInput.value.match(/^Session \d+$/)) {
      sessionInput.value = "";
    }
  }
});

// Use placeholder if empty
async function startDetection() {
  let sessionName = sessionInput.value.trim();
  if (!sessionName) {
    sessionName = sessionInput.placeholder || await generateSessionName(classroomId);
  }
}
```

### Video Source Control Logic
```javascript
// Disabled by default in HTML
<select id="videoSource" disabled>

// Enable when classroom selected
if (selectedClassroomId) {
  videoSourceSelect.disabled = false;
} else {
  videoSourceSelect.disabled = true;
}

// Validate on change
document.getElementById("videoSource").addEventListener("change", async function() {
  const classroomId = document.getElementById("classroomSelect").value;
  if (!classroomId) {
    alert("⚠️ Please select a classroom first");
    this.value = "";
    return;
  }
  // ... rest of logic
});
```

### Initialization Logic
```javascript
// Wait for DOM to load
document.addEventListener("DOMContentLoaded", function() {
  loadUserInfo();
  loadClassroomsForSelection();
  // ... other initializations
});
```

---

## User Experience Improvements

### Before
- Session name: Had default value "Session 1" (couldn't see placeholder)
- Video source: Could be selected before classroom
- Classroom loading: Sometimes failed to load
- Video source: Stayed on previous selection after stop

### After
- Session name: Shows placeholder that updates per classroom, user can override
- Video source: Disabled until classroom selected (enforced workflow)
- Classroom loading: Reliable loading with DOMContentLoaded
- Video source: Automatically resets after stop/cancel

---

## Workflow Enforced

1. **Select Classroom** (required first step)
   - Video source becomes enabled
   - Session name placeholder updates

2. **Select Video Source** (now enabled)
   - Can choose webcam, camera, or pre-recorded
   - Status indicator updates

3. **Enter Session Name** (optional)
   - Can use auto-generated name (placeholder)
   - Or type custom name

4. **Start Detection**
   - Uses custom name if entered
   - Uses placeholder if empty

5. **Stop Detection**
   - Video source resets
   - Ready for next session

---

## Edge Cases Handled

1. **No classroom selected**: Video source disabled
2. **Classroom deselected**: Video source disabled and reset
3. **Modal closed without action**: Video source resets
4. **Connection failed**: Video source resets
5. **Video ended naturally**: Video source resets
6. **Stop button clicked**: Video source resets
7. **Connection successful**: Video source stays (correct)
8. **Video selected**: Video source stays (correct)
9. **Empty session name**: Uses placeholder value
10. **Custom session name**: Uses custom value

