# Personal Online Banking Training Guide

## Overview

This guide covers the member-facing online banking experience, including sign-in procedures, account navigation, security features, and the "Remember This Device" functionality.

## Sign-In Experience

### Login Page

The login page is accessed at: **www.blossombank.com/login**

**Login Fields:**
- Username (6-20 characters)
- Password (8-20 characters, complex requirements)
- "Remember Me" checkbox for username only
- "Remember This Device" checkbox for MFA bypass

### Authentication Flow

**Standard Login (Unknown Device):**
1. Member enters username and password
2. System validates credentials
3. MFA challenge is presented
4. Member enters verification code
5. Optional: "Remember This Device" prompt
6. Member accesses account

**Remembered Device Login:**
1. Member enters username and password
2. System recognizes device
3. Direct access granted (no MFA required)
4. Unless: unusual activity detected, or > 30 days since last login

### Multi-Factor Authentication (MFA)

**Verification Methods:**
- **SMS Code**: 6-digit code sent to registered phone
- **Email Code**: 6-digit code sent to registered email
- **Authenticator App**: Time-based one-time password (TOTP)
- **Voice Call**: Automated call reads 6-digit code

**Code Validity:**
- SMS/Email codes expire after 10 minutes
- Authenticator codes refresh every 30 seconds
- Maximum 3 attempts before lockout
- New code can be requested after 60 seconds

### Why Multiple Verification Codes?

Members may receive multiple codes when:
1. They requested a new code before using the first
2. They're logging in from a new/unrecognized device
3. Their "Remember This Device" setting has expired
4. They've cleared cookies or are using private browsing
5. System detected unusual login patterns

**Best Practice:** Use the most recent code received.

## Remember This Device Feature

### How It Works

When a member checks "Remember This Device":
- A secure token is stored in their browser
- Token is unique to that device and browser
- Next login skips MFA step
- Token is validated each login

### Expiration Rules

The "Remember This Device" setting expires:
- **After 30 days** of no login from that device
- **After 90 days** regardless of login activity
- **Immediately** if member clears browser cookies
- **Immediately** if member logs in from different browser
- **Immediately** if suspicious activity is detected
- **When member resets password** (all devices forgotten)

### Device Limits

- Maximum of 5 remembered devices per member
- Adding 6th device removes oldest remembered device
- Member can view and manage devices in Settings

### Managing Remembered Devices

In Online Banking > Settings > Security > Manage Devices:
- View all remembered devices
- See last login date for each
- Device type and browser shown
- Remove individual devices
- "Forget All Devices" option available

## Session Management

### Session Timeout

- Active session timeout: **10 minutes** of inactivity
- Warning appears at 9 minutes
- "Stay Logged In" extends session
- After timeout, must re-authenticate

### Concurrent Sessions

- Only one active session per member allowed
- Logging in from second device ends first session
- First session sees "Session ended - logged in elsewhere"

### Secure Logout

Members should always:
- Click "Log Out" when finished
- Not just close browser
- Especially on shared/public computers

## Mobile App Sign-In

### Biometric Authentication

On enrolled mobile devices:
- **Face ID** (iOS) or **Face Unlock** (Android)
- **Touch ID** (iOS) or **Fingerprint** (Android)
- Falls back to password if biometric fails 3 times

### Mobile Device Registration

First-time mobile login:
1. Download Blossom Bank app
2. Enter username and password
3. Complete MFA verification
4. Optional: Enable biometric login
5. Device is registered

### Mobile Session Duration

- Mobile app sessions last 15 minutes
- Background app retains session for 5 minutes
- Force closing app ends session immediately
- Biometric re-authentication is quick

## Common Sign-In Issues

### "Invalid Username or Password"

Troubleshooting steps:
1. Verify Caps Lock is off
2. Try typing password in visible field first
3. Check for extra spaces
4. Verify correct username
5. Try "Forgot Password" if unsure

### "Account Locked"

Member sees this after:
- 5 failed login attempts
- Waiting 30 minutes unlocks automatically
- Or contact us for immediate unlock

### "Verification Code Not Received"

Check:
- Is phone number correct in profile?
- Check spam folder for email codes
- Wait 60 seconds and request new code
- Try alternate verification method
- Verify no carrier blocks on short codes

### "Session Expired"

This occurs when:
- 10+ minutes of inactivity
- Logged in from another device
- Browser crashed/closed
- Internet connectivity lost

Solution: Simply log in again

## Security Features

### Login Notifications

Members receive notifications for:
- Successful login from new device
- Multiple failed login attempts
- Password change
- Security settings changes

### Activity Log

Members can view:
- Last 90 days of login history
- Date, time, location (approximate)
- Device and browser used
- Successful and failed attempts

### Security Alerts

Automatic alerts for:
- Login from new geographic location
- Login at unusual time
- Large transactions
- Profile changes

## Password Requirements

**Complexity Rules:**
- Minimum 8 characters, maximum 20
- At least 1 uppercase letter
- At least 1 lowercase letter
- At least 1 number
- At least 1 special character (!@#$%^&*)
- Cannot contain username
- Cannot be any of last 12 passwords

**Password Expiration:**
- Passwords do not expire for regular members
- Business accounts: 90-day expiration
- System prompts password change if compromised (breach detection)

---
*Document Version: 4.0 | Last Updated: March 2024 | Classification: Training Material*
