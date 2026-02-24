# Security Policy

## Supported Versions

Currently supported versions with security updates:

| Version | Supported          |
| ------- | ------------------ |
| 1.0.x   | :white_check_mark: |

## Reporting a Vulnerability

We take the security of Face Attendance System for School (FASS) seriously. If you discover a security vulnerability, please follow these steps:

### How to Report

1. **DO NOT** open a public issue
2. Email the security team at: [your-email@example.com]
3. Include the following information:
   - Description of the vulnerability
   - Steps to reproduce
   - Potential impact
   - Suggested fix (if any)

### What to Expect

- **Acknowledgment**: Within 48 hours
- **Initial Assessment**: Within 1 week
- **Status Updates**: Every week until resolved
- **Resolution**: Depends on severity and complexity

### Security Best Practices for Users

When deploying FASS, follow these security guidelines:

#### 1. Data Protection
- Store database files securely
- Encrypt sensitive data at rest
- Use secure file permissions
- Regular backups with encryption

#### 2. Network Security
- Use HTTPS for web dashboard
- Implement firewall rules
- Restrict network access
- Use VPN for remote access

#### 3. Authentication
- Use strong passwords (12+ characters)
- Change default credentials immediately
- Implement password policies
- Enable session timeouts

#### 4. Access Control
- Follow principle of least privilege
- Regular access reviews
- Separate admin and user accounts
- Log all access attempts

#### 5. System Hardening
- Keep system updated
- Disable unnecessary services
- Use latest Python version
- Update dependencies regularly

#### 6. Privacy Compliance
- Follow GDPR/local privacy laws
- Obtain consent for face data collection
- Implement data retention policies
- Provide data deletion mechanisms
- Document data processing activities

#### 7. Monitoring
- Enable logging
- Monitor for suspicious activity
- Regular security audits
- Incident response plan

### Known Security Considerations

#### Face Data Privacy
- Face encodings are stored locally
- No cloud transmission by default
- Implement access controls
- Regular data audits recommended

#### Web Dashboard
- Default runs on localhost only
- Change host/port for production
- Use reverse proxy (nginx/Apache)
- Implement rate limiting

#### Database Security
- SQLite database not encrypted by default
- Consider SQLCipher for encryption
- Secure file permissions (600)
- Regular backups

#### Camera Access
- Camera access requires permissions
- No remote camera access by default
- Audit camera usage logs

### Security Features

FASS includes these security features:

- ✅ Password hashing (bcrypt)
- ✅ Session management
- ✅ SQL injection prevention (parameterized queries)
- ✅ Input validation
- ✅ Error handling (no sensitive info in errors)
- ✅ Logging and audit trails
- ✅ Liveness detection (anti-spoofing)
- ✅ Access control (role-based)

### Vulnerability Disclosure Timeline

1. **Day 0**: Vulnerability reported
2. **Day 1-2**: Acknowledgment sent
3. **Day 3-7**: Initial assessment
4. **Day 7-30**: Fix development
5. **Day 30-60**: Testing and validation
6. **Day 60+**: Public disclosure (after fix released)

### Security Updates

Security updates are released as:
- **Critical**: Immediate patch release
- **High**: Within 1 week
- **Medium**: Within 1 month
- **Low**: Next regular release

### Hall of Fame

We recognize security researchers who responsibly disclose vulnerabilities:

(List will be maintained here)

### Contact

For security concerns:
- Email: [security-email@example.com]
- PGP Key: [Link to PGP key if available]

For general questions:
- GitHub Issues: [Link to issues]
- Documentation: [Link to docs]

---

**Note**: Replace placeholder email addresses with actual contact information before deploying.
