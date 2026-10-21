# Invoice reminders

Drafts a payment reminder for an overdue invoice and posts it to a webhook — your email service, or a chat
channel. When the customer has no email on file, the invoice is flagged instead.

**Comes with tests.** Open the workflow and it is already on **Test with → Overdue invoice sends a reminder**.
Run all three cases: the send step dry-runs in a test, so you see exactly what it would post (under *Sent*)
and nothing goes out.

Before running it for real, set the `webhook_url` variable to your own endpoint.
