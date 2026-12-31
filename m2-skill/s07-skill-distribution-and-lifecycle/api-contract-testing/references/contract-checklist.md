# OpenAPI Contract Diff Checklist

Read on demand when classifying API specification changes.

## Breaking Changes (Must Flag Before Release)
- Removing an endpoint, HTTP method, response status code, or response field.
- Making an optional request field required or changing a field's type.
- Narrowing an enum or adding stricter validation constraints on existing request fields.
- Changing authentication scheme or required OAuth scope on an existing route.

## Non-Breaking Changes
- Adding an optional request field or a new response field.
- Adding a new endpoint or optional query parameter with a safe default.
- Updating descriptions, examples, or internal tag groupings without altering payloads.
