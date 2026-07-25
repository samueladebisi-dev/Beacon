---
title: Account security and permissions
category: Security
version: 4
---
# Account security and permissions

## Roles
Cobalt has four member roles: Owner, Admin, Member and Guest. Owners can manage billing and delete the workspace. Admins can manage members and settings but not billing. Members create and edit projects. Guests can only see projects they are invited to.

## Audit logs
Audit logs record sign-ins, permission changes, exports and deletions. They are available on the Business and Enterprise plans and are kept for 12 months. Owners can export the log as CSV.

## Security alerts
Cobalt emails you when your account is accessed from a new device or country. If the sign-in was not you, choose **This wasn't me** in the email to sign out all sessions and force a password reset.

## Reporting a vulnerability
Report security issues to security@cobaltworks.example. Cobalt acknowledges reports within 2 business days and runs a private bug bounty program.

## Encryption
Data is encrypted in transit with TLS 1.2 or higher and at rest with AES-256. Encryption keys are rotated every 90 days.

## Compromised account steps
If you think your account was compromised, change your password, turn on 2FA, and end all active sessions in **Profile > Security > Active sessions**. Then contact support so we can review recent activity.

## API tokens and security
Treat API tokens like passwords. Owners can revoke any token in **Settings > API**. Revoked tokens stop working within 60 seconds.

## Compliance
Cobalt holds SOC 2 Type II and ISO 27001 certifications. Reports are available under NDA to Business and Enterprise customers.
