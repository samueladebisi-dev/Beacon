---
title: Logging in and authentication
category: Account
version: 4
---
# Logging in and authentication

## Ways to sign in
You can sign in with your email and password, with Google, with Microsoft, or with your company's SAML single sign-on (SSO). SAML SSO is available on the Business and Enterprise plans only.

## Two-factor authentication
Two-factor authentication (2FA) adds a second step when you sign in. Turn it on in **Profile > Security > Two-factor authentication**. Cobalt supports authenticator apps (such as Google Authenticator or 1Password) and hardware security keys. SMS codes are not supported because text messages can be intercepted. When you turn on 2FA, Cobalt shows 10 single-use backup codes. Store them somewhere safe.

## If you lose your 2FA device
Use one of your backup codes at the sign-in prompt. If you have no backup codes left, contact support and prove your identity. Identity checks take up to 3 business days. Workspace owners on the Business plan can also reset 2FA for a member from **Settings > Members**.

## Sessions
A web session stays active for 30 days if you choose **Keep me signed in**, otherwise it ends after 12 hours of inactivity. You can see and end active sessions in **Profile > Security > Active sessions**.

## Account lockout
After 5 failed sign-in attempts in 15 minutes, Cobalt locks sign-in for that account for 30 minutes. A successful password reset unlocks the account immediately.

## Single sign-on administrators
Workspace owners can require SSO for every member. When SSO is required, members can no longer sign in with a password.
