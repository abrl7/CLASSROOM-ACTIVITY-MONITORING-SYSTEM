# Live Feed Debugging Guide

## Issue: Classrooms Not Loading

### Symptoms
- Classroom dropdown shows "Loading classrooms..." forever
- No classrooms appear in dropdown
- Classrooms work fine in Analytics and Classroom pages

### Debugging Steps

1. **Open Browser Console** (F12)
   - Look for debug messages starting with `[DEBUG]`
   - Look for error messages starting with `[ERROR]`

2. **Check Console Output**
   - Should see: `[DEBUG] DOM Content Loaded - Initializing...`
   - Should see: `[DEBUG] Calling loadClassroomsForSelection...`
   - Should see: `[DEBUG] Loading classrooms...`
   - Should see: `[DEBUG] Response status: 200`
   - Should see: `[DEBUG] Response data: {...}`
   - Should see: `[DEBUG] Found X classrooms`
   - Should see: `[DEBUG] Classrooms loaded successfully`

3. **Common Issues**

   **Issue A: 403 Forbidden**
   - Response status: 403
   - Error: "Only admins can manage classrooms"
   - Solution: Make sure you're logged in as admin

   **Issue B: Network Error**
   - Error: "Failed to fetch"
   - Solution: Check if backend server is running

   **Issue C: Empty Response**
   - Response data: `{success: true, classrooms: []}`
   - Solution: No classrooms in database, create some first

   **Issue D: Element Not Found**
   - Error: "Classroom select element not found!"
   - Solution: DOM not ready, increase timeout in initialization

4. **Manual Test**
   - Open browser console
   - Type: `loadClassroomsForSelection()`
   - Press Enter
   - Check if classrooms load

5. **API Test**
   - Open new browser tab
   - Go to: `http://localhost:5000/api/classrooms`
   - Should see JSON with classrooms list
   - If 403 error, you're not logged in as admin

### Changes Made

1. **Added Debug Logging**
   - Console logs at every step
   - Shows response status and data
   - Shows number of classrooms found

2. **Added Timeout**
   - 100ms delay before loading classrooms
   - Ensures DOM is fully ready

3. **Better Error Handling**
   - Checks if select element exists
   - Shows specific error messages
   - Handles empty responses

4. **Disabled Session Name**
   - Session name input disabled by default
   - Enabled only when classroom selected
   - Prevents user from entering session name without classroom

### Testing Checklist

- [ ] Open Live Feed page
- [ ] Open browser console (F12)
- [ ] Check for debug messages
- [ ] Verify classrooms load in dropdown
- [ ] Verify session name is disabled
- [ ] Select classroom
- [ ] Verify session name is enabled
- [ ] Verify video source is enabled
- [ ] Verify session name placeholder updates

### Expected Console Output

```
[DEBUG] DOM Content Loaded - Initializing...
[DEBUG] Calling loadClassroomsForSelection...
[DEBUG] Loading classrooms...
[DEBUG] Response status: 200
[DEBUG] Response data: {success: true, classrooms: [{...}, {...}]}
[DEBUG] Found 3 classrooms
[DEBUG] Classrooms loaded successfully
```

### If Still Not Working

1. Check if you're logged in as admin (not student)
2. Check if backend server is running
3. Check if classrooms exist in database
4. Try refreshing the page (Ctrl+F5)
5. Try clearing browser cache
6. Check browser console for JavaScript errors
7. Try in incognito/private mode
8. Try different browser

### Quick Fix

If classrooms still don't load, try this in browser console:

```javascript
// Force reload classrooms
setTimeout(() => {
  fetch("/api/classrooms")
    .then(r => r.json())
    .then(data => {
      console.log("Classrooms:", data);
      const select = document.getElementById("classroomSelect");
      select.innerHTML = '<option value="">-- Select Classroom --</option>';
      data.classrooms.forEach(c => {
        const opt = document.createElement("option");
        opt.value = c.id;
        opt.textContent = c.classroom_name;
        select.appendChild(opt);
      });
    });
}, 500);
```
