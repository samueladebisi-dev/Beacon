---
title: API access and webhooks
category: Developers
version: 4
---
# API access and webhooks

## Who can use the API
The Cobalt REST API is available on Pro, Business and Enterprise plans. The Free plan does not include API access.

## Create an API token
Owners and admins can create a personal API token in **Settings > API > Create token**. Cobalt shows the token only once, so copy it immediately. Each user can have up to 10 active tokens. Tokens never expire unless you set an expiry date when you create them.

## Authentication
Send the token in the Authorization header as `Authorization: Bearer YOUR_TOKEN`. All requests must use HTTPS to the base URL https://api.cobaltworks.example/v2.

## Rate limits
The default limit is 100 requests per minute per token on Pro and 600 requests per minute on Business. Enterprise limits are set in the contract. When you exceed the limit, the API returns HTTP status 429 and a Retry-After header that tells you how many seconds to wait.

## Common errors
A 401 status means the token is missing or invalid. A 403 means the token's owner does not have permission. A 404 means the resource does not exist. A 500 status means a problem on Cobalt's side, so retry with backoff and check the status page.

## Webhooks
Webhooks send a POST request to your URL when an event happens, such as `task.created` or `comment.added`. Cobalt signs each webhook with an HMAC SHA-256 signature in the X-Cobalt-Signature header. If your endpoint does not return a 2xx response within 10 seconds, Cobalt retries up to 5 times over 24 hours.

## SDKs
Official SDKs are available for JavaScript and Python. Both are open source on GitHub.

## Pagination
List endpoints return up to 50 items per page by default. The maximum page size is 200 items. Use the `next_cursor` value from the response to get the next page.
