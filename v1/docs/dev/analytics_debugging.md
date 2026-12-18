# Analytics Not Displaying - Debugging Guide

## Issue
Behavior analytics are not displaying in Analytics page or Records page for any sessions.

## Debugging Steps Added

### 1. Enhanced Logging in `get_session_behavior_analytics()`

Added debug logging to track:
- Session ID being queried
- Whether session exists in database
- Database ID of session
- Number of behavior analytics rows found
- Sample sessions if session not found
- Total analytics count if no rows found

### 2. Check Backend Console

When viewing a session, check the backend console for these messages:

```
[DEBUG] Found session with database ID: X
[DEBUG] Found Y behavior analytics rows for session_db_id X
[INFO] Retrieved analytics for session SESSION_ID: {...}
```

### 3. Common Issues

**Issue A: Session Not Found**
```
[WARNING] Session live_1234567890 not found in database
[DEBUG] Sample sessions in database: ['live_xxx', 'live_yyy']
```
**Cause**: Session ID mismatch or session not saved
**Solution**: Check if session was properly saved after detection

**Issue B: No Analytics Rows**
```
[DEBUG] Found session with database ID: 5
[DEBUG] Found 0 behavior analytics rows for session_db_id 5
[DEBUG] Total behavior_analytics rows in database: 0
```
**Cause**: Analytics not saved during detection
**Solution**: Check if `save_behavior_analytics()` is being called

**Issue C: Analytics Exist But Not Displayed**
```
[DEBUG] Found 7 behavior analytics rows for session_db_id 5
[INFO] Retrieved analytics for session: {sitting: {count: 100, ...}}
```
**Cause**: Frontend not displaying data correctly
**Solution**: Check browser console for JavaScript errors

## Testing Steps

### 1. Run a Detection Session
1. Go to Live Feed page
2. Select classroom
3. Select video source (pre-recorded recommended for testing)
4. Start detection
5. Let it run for at least 10 seconds
6. Stop detection
7. Check backend console for "Session saved" messages

### 2. View Analytics
1. Go to Analytics page
2. Select the same classroom
3. Click "View" on the session
4. Check backend console for debug messages
5. Check browser console (F12) for errors

### 3. Check Database Directly

If analytics still not showing, check database:

```sql
-- Check if session exists
SELECT * FROM sessions WHERE session_id LIKE 'live_%' ORDER BY id DESC LIMIT 5;

-- Check if analytics exist
SELECT s.session_id, s.session_name, ba.behavior, ba.count 
FROM sessions s 
LEFT JOIN behavior_analytics ba ON s.id = ba.session_id 
ORDER BY s.id DESC LIMIT 20;
```

## Expected Flow

### When Detection Stops:

1. **`stopDetection()` called** (frontend)
2. **`/stop_live_detection` API** (backend)
3. **`save_session_to_db()`** - Saves session to `sessions` table
4. **`save_behavior_analytics()`** - Saves each behavior to `behavior_analytics` table
5. **Console logs**: "Session saved", "Behavior analytics saved"

### When Viewing Analytics:

1. **`viewSession(sessionId)` called** (frontend)
2. **`/get_analytics?db_session_id=X` API** (backend)
3. **`get_session_behavior_analytics(sessionId)`** - Queries database
4. **Returns analytics object** to frontend
5. **`displayBehaviorAnalytics()`** - Renders charts and tables

## Quick Fix

If analytics are not saving, check `app.py` in the `stop_live_detection` route:

```python
# Should have these calls:
save_session_to_db(...)
for behavior, data in analytics['analytics'].items():
    save_behavior_analytics(session_id, behavior, data['count'], data['avg_confidence'])
```

## Frontend Display

Check `templates/analytics.html` for `displayBehaviorAnalytics()` function:
- Should receive analytics object
- Should create charts
- Should display behavior counts

## Next Steps

1. Run a test detection session
2. Check backend console for debug messages
3. Share the console output to identify the issue
4. Check if session is saved: Look for "[INFO] Session X saved to database"
5. Check if analytics are saved: Look for "[INFO] Behavior analytics saved"
