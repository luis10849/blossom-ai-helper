# Login Security Items Reference

## Overview

This comprehensive reference document covers all security-related items for member login, including password policies, account lockout rules, MFA requirements, and security best practices.

## Password Policy

### Password Requirements

All member passwords must meet these requirements:

| Requirement | Details |
|-------------|---------|
| Minimum Length | 8 characters |
| Maximum Length | 20 characters |
| Uppercase Letters | At least 1 required |
| Lowercase Letters | At least 1 required |
| Numbers | At least 1 required |
| Special Characters | At least 1 required (!@#$%^&*()_+-=) |
| Username | Cannot contain username |
| Account Number | Cannot contain account number |
| SSN | Cannot contain SSN digits |
| Sequential | No more than 3 sequential characters |
| Repeated | No more than 3 repeated characters |
| Dictionary Words | Common words blocked |
| Previous Passwords | Cannot reuse last 12 passwords |

### Password Strength Meter

The login page shows password strength:
- **Weak** (Red): Meets minimum requirements only
- **Fair** (Orange): Exceeds length requirement
- **Strong** (Green): Exceeds multiple requirements
- **Very Strong** (Blue): Maximum complexity achieved

### Password Change Triggers

Members must change password when:
1. First login after staff-issued temporary password
2. Password found in known breach database
3. Business account 90-day expiration
4. Requested by member
5. Security incident response

### Password Reset Process

**Self-Service Reset:**
1. Click "Forgot Password" on login page
2. Enter username
3. Select verification method (email or SMS)
4. Enter 6-digit verification code
5. Create new password meeting requirements
6. Confirm new password
7. Login with new password

**Password Reset Email/SMS:**
- Contains one-time link (not the new password)
- Link expires in 24 hours
- Link can only be used once
- If expired, must restart process

## Account Lockout Rules

### Lockout Triggers

| Trigger | Lockout Duration |
|---------|------------------|
| 5 failed password attempts | 30 minutes |
| 3 failed MFA attempts | 15 minutes |
| 3 failed security question attempts | 30 minutes |
| Suspected fraud | Until reviewed |
| Member request | Until unlocked |

### Lockout Counter Reset

- Counter resets after successful login
- Counter resets after lockout period expires
- Counter does NOT reset at midnight
- Counter is per-username, not per-device

### Unlock Options

**Automatic Unlock:**
- Wait for lockout period to expire
- No action needed
- Login attempts during lockout extend timer

**Self-Service Unlock:**
- Use "Forgot Password" to reset password
- Successfully completing reset unlocks account
- New password required (cannot keep old)

**Staff-Assisted Unlock:**
- Member calls or visits branch
- Staff verifies identity (2 factors)
- Staff unlocks via MAGIC
- Existing password remains valid

### Lockout Notifications

Member receives:
- Email notification of lockout
- SMS if phone number on file
- Notification includes:
  - Time of lockout
  - Number of failed attempts
  - How to unlock
  - Fraud reporting if not them

## Multi-Factor Authentication (MFA)

### MFA Requirements

MFA is required for:
- All logins from unrecognized devices
- First login after password change
- High-risk transactions (external transfers, wire)
- Profile security changes
- Adding new payees/recipients

MFA is NOT required for:
- Remembered devices (within expiration)
- Biometric login on registered mobile devices
- Viewing account balances only (low-risk session)

### MFA Methods Ranked by Security

1. **Authenticator App** (Most Secure)
   - TOTP (Time-based One-Time Password)
   - Works offline
   - Cannot be intercepted via SIM swap

2. **Push Notification**
   - Mobile app receives approval request
   - One-tap approval
   - Shows login details for verification

3. **Voice Call**
   - Automated call to registered phone
   - Code read aloud
   - Landline option for non-mobile users

4. **SMS Code** (Least Secure but Most Common)
   - Text message to registered phone
   - Vulnerable to SIM swap attacks
   - Default method for most members

### MFA Code Details

| Method | Code Length | Validity | Max Attempts |
|--------|-------------|----------|--------------|
| SMS | 6 digits | 10 minutes | 3 |
| Email | 6 digits | 10 minutes | 3 |
| Authenticator | 6 digits | 30 seconds | 3 |
| Voice | 6 digits | 10 minutes | 3 |

### New Device MFA Flow

When logging in from new device:
1. Credentials validated
2. Device fingerprint checked (not recognized)
3. MFA challenge presented
4. Member selects verification method
5. Code sent/generated
6. Member enters code
7. "Remember This Device" option shown
8. Access granted

## Security Questions

### Question Setup

Members select 3 questions from list of 15:
- Questions about memorable facts
- Answers should be easy to remember
- Answers are case-insensitive
- Minimum 3 characters per answer

### When Questions Are Used

Security questions verify identity for:
- Password reset (alternate to MFA)
- Unlocking account via phone
- High-risk transactions
- Profile changes

### Question Lockout

- 3 failed attempts = 30 minute lockout
- Cannot be bypassed during lockout
- Staff cannot see answers (hashed)

## Device Security

### Device Fingerprinting

System tracks:
- Browser type and version
- Operating system
- Screen resolution
- Installed plugins
- Time zone
- Language settings

### Trusted Device Expiration

Remember This Device expires:
- **30 days** since last login from device
- **90 days** maximum regardless of activity
- Immediately if cookies cleared
- Immediately if password changed
- When member removes device manually

### Device Management

Members can manage devices at:
Settings > Security > Manage Devices

Actions available:
- View all trusted devices
- See last activity date
- Remove specific devices
- Remove all devices

## Session Security

### Session Timeout Rules

| Scenario | Timeout |
|----------|---------|
| Web browser inactive | 10 minutes |
| Mobile app inactive | 15 minutes |
| Mobile app backgrounded | 5 minutes |
| High-security action | 5 minutes |

### Session Security Features

- Sessions encrypted end-to-end
- Session tokens not stored in URL
- Sessions invalidated on logout
- Only one active session per member
- IP address changes require re-auth

## Incident Response

### Suspicious Activity Detected

System may:
- Require additional MFA
- Lock account temporarily
- Send alert to member
- Flag for fraud review

### Member Reports Unauthorized Access

Steps:
1. Lock account immediately
2. Reset password
3. Clear all trusted devices
4. Review recent transactions
5. Issue new debit card if needed
6. Document in fraud system

### Breach Response

If member's credentials found in breach:
1. Account flagged automatically
2. Password change required at next login
3. Member notified via email
4. All sessions terminated
5. Monitor account for 30 days

---
*Document Version: 5.2 | Last Updated: January 2024 | Classification: Security Policy*
