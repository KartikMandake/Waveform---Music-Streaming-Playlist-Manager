# Amazon S3 setup for Waveform

This guide describes the preserved **legacy Express backend** in `backend/`. The new presentation prototype uses local MinIO through Docker Compose; follow the root README for its current setup. The existing AWS S3 implementation remains available as legacy reference and is not part of the new default runtime.

Waveform uploads song audio, cover images, and album artwork through the backend to a private S3 bucket. MongoDB stores permanent `s3://bucket/waveform/...` references in the existing `audioUrl` and `imageUrl` fields. API responses replace these references with signed GET URLs valid for one hour (or less if the AWS credentials expire sooner). Reload the page to fetch fresh URLs after expiration. Existing Cloudinary URLs and bundled sample paths continue to work; existing files are not automatically migrated.

## 1. Create a bucket

In the AWS S3 console, create a general purpose bucket with a globally unique name, such as `waveform-media-your-unique-suffix`. Choose your region, such as Mumbai (`ap-south-1`). Keep **Block all public access** enabled and **Object Ownership: Bucket owner enforced**. Default SSE-S3 encryption is sufficient for this setup. Do not enable public website hosting or add a public-read policy.

S3 storage, requests, and data transfer can incur AWS charges. No AWS resources are created by installing or starting this project.

## 2. Grant the backend access

For local development, create an IAM identity with the following policy, replacing `YOUR_BUCKET_NAME`. Attach this as an **IAM permissions policy**, not a bucket policy. Do not use AWS root access keys.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:PutObject", "s3:GetObject", "s3:DeleteObject"],
      "Resource": "arn:aws:s3:::YOUR_BUCKET_NAME/waveform/*"
    }
  ]
}
```

The application does not need bucket administration or bucket listing permissions. For AWS-hosted production, attach this policy to the backend's IAM role instead of configuring long-lived access keys. If your organization requires a customer-managed KMS key, its permissions must also be configured; this guide assumes the default SSE-S3 encryption.

## 3. Configure backend/.env

Preserve your MongoDB and Clerk settings and add:

```dotenv
AWS_REGION=ap-south-1
AWS_S3_BUCKET=YOUR_BUCKET_NAME
AWS_ACCESS_KEY_ID=YOUR_LOCAL_ACCESS_KEY_ID
AWS_SECRET_ACCESS_KEY=YOUR_LOCAL_SECRET_ACCESS_KEY
```

Only set `AWS_SESSION_TOKEN` when using temporary credentials. If you use an AWS profile or an IAM role, omit the access-key, secret-key, and session-token entries; the AWS SDK uses its standard credential provider chain. `AWS_PROFILE=your-profile-name` can select a local AWS profile.

Never put AWS secrets in `frontend/.env`, variables prefixed with `VITE_`, or Git. Backend `.env` is ignored by Git. Remove obsolete `CLOUDINARY_*` entries after switching.

## 4. Install and run

From the project root:

```powershell
npm ci --prefix backend
npm run dev --prefix backend
```

In a second terminal:

```powershell
npm run dev --prefix frontend
```

MongoDB and Clerk must be configured for the full app. Sign in with the email configured in `ADMIN_EMAIL`, open the admin dashboard, and upload a song with its image or an album image. Uploaded objects appear under `waveform/audio/` and `waveform/images/`. Files must be nonempty and no larger than 10 MB each. Supported audio types: MP3, WAV, OGG, M4A, AAC, WebM audio, and FLAC. Images: JPEG, PNG, WebP, GIF, and AVIF. Browser support determines which audio formats play.

The frontend upload form sends files to the backend; only the backend talks to S3 for uploads. Standard image display and audio playback use signed URLs and do not require opening your bucket to public access or adding browser upload CORS rules.

## 5. Verify

- Upload a song and play it. Inspect the S3 bucket for its audio and image objects.
- Reload the app and confirm that playback and artwork still work. Database values should remain `s3://...` references, not signed URLs.
- Delete the test song in the admin dashboard and confirm that its S3 objects are removed. Album deletion also removes the associated songs' media.
- Run `npm test --prefix backend` for automated tests with mocked S3 requests. These tests do not use AWS or MongoDB.

If bucket versioning is enabled, deleting an object leaves older versions behind; configure an appropriate lifecycle policy if you need those removed.

## Troubleshooting

- **Missing region or bucket:** fill in `AWS_REGION` and `AWS_S3_BUCKET`, then restart the backend.
- **CredentialsProviderError:** configure local credentials, an AWS profile, or an IAM role.
- **AccessDenied:** check IAM permissions, bucket policy restrictions, and that the bucket name and `waveform/*` prefix match the policy.
- **Wrong region:** use the region where you created the bucket.
- **Expired media URL:** reload the page to obtain fresh signed URLs.
- **Old Cloudinary media:** existing links still work while those objects remain available. Upload replacements to move them into S3.

## References

- [AWS SDK for JavaScript S3 examples](https://docs.aws.amazon.com/sdk-for-javascript/v3/developer-guide/javascript_s3_code_examples.html)
- [S3 presigned URLs and expiration](https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-presigned-url.html)
- [S3 policy examples](https://docs.aws.amazon.com/AmazonS3/latest/userguide/example-bucket-policies.html)
