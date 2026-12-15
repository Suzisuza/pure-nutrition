output "website_url" {
  description = "Public HTTPS URL for the Pure Nutrition app."
  value       = "https://${aws_instance.app.public_ip}"
}

output "instance_id" {
  description = "EC2 instance identifier."
  value       = aws_instance.app.id
}

output "public_ip" {
  description = "Public IPv4 address for the app."
  value       = aws_instance.app.public_ip
}
