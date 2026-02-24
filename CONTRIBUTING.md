# Contributing to FASS

Thank you for your interest in contributing to Face Attendance System for School (FASS)! This document provides guidelines for contributing to the project.

## Table of Contents

- [Code of Conduct](#code-of-conduct)
- [Getting Started](#getting-started)
- [How to Contribute](#how-to-contribute)
- [Development Setup](#development-setup)
- [Coding Standards](#coding-standards)
- [Testing](#testing)
- [Pull Request Process](#pull-request-process)
- [Reporting Bugs](#reporting-bugs)
- [Suggesting Features](#suggesting-features)

## Code of Conduct

By participating in this project, you agree to maintain a respectful and inclusive environment for all contributors.

### Our Standards

- Be respectful and inclusive
- Accept constructive criticism gracefully
- Focus on what's best for the community
- Show empathy towards others

## Getting Started

1. **Fork the repository**
2. **Clone your fork**
   ```bash
   git clone https://github.com/your-username/fass.git
   cd fass
   ```
3. **Add upstream remote**
   ```bash
   git remote add upstream https://github.com/original-owner/fass.git
   ```
4. **Create a branch**
   ```bash
   git checkout -b feature/your-feature-name
   ```

## How to Contribute

### Types of Contributions

We welcome various types of contributions:

- 🐛 **Bug fixes**
- ✨ **New features**
- 📝 **Documentation improvements**
- 🧪 **Tests**
- 🎨 **UI/UX improvements**
- ♻️ **Code refactoring**
- 🌐 **Translations**

### Areas for Contribution

- **Core Features**: Face detection, recognition algorithms
- **Web Dashboard**: UI improvements, new features
- **Documentation**: Guides, tutorials, API docs
- **Testing**: Unit tests, integration tests
- **Performance**: Optimization, benchmarking
- **Security**: Security audits, improvements
- **Accessibility**: Making the system more accessible

## Development Setup

### Prerequisites

- Python 3.8+
- Git
- Virtual environment tool

### Setup Steps

1. **Create virtual environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   pip install -r requirements-dev.txt  # If available
   ```

3. **Initialize database**
   ```bash
   python -m src.utils.init_db
   ```

4. **Run tests**
   ```bash
   pytest tests/
   ```

5. **Run the application**
   ```bash
   python main.py
   ```

## Coding Standards

### Python Style Guide

We follow [PEP 8](https://www.python.org/dev/peps/pep-0008/) with some modifications:

- **Line length**: 100 characters (not 79)
- **Indentation**: 4 spaces
- **Quotes**: Double quotes for strings
- **Imports**: Grouped and sorted

### Code Style

```python
# Good
def process_attendance(student_id: str, timestamp: datetime) -> bool:
    """
    Process attendance for a student.
    
    Args:
        student_id: Student identification number
        timestamp: Time of attendance
    
    Returns:
        True if successful, False otherwise
    """
    try:
        # Implementation
        return True
    except Exception as e:
        logger.error(f"Error processing attendance: {e}")
        return False
```

### Documentation

- **Docstrings**: Use Google style docstrings
- **Comments**: Explain why, not what
- **Type hints**: Use type hints for function parameters and returns
- **README**: Update if adding new features

### Naming Conventions

- **Variables**: `snake_case`
- **Functions**: `snake_case`
- **Classes**: `PascalCase`
- **Constants**: `UPPER_SNAKE_CASE`
- **Private**: `_leading_underscore`

## Testing

### Running Tests

```bash
# Run all tests
pytest tests/

# Run with coverage
pytest --cov=src tests/

# Run specific test file
pytest tests/test_recognition.py

# Run specific test
pytest tests/test_recognition.py::test_face_detection
```

### Writing Tests

- Write tests for new features
- Maintain or improve code coverage
- Use descriptive test names
- Follow AAA pattern (Arrange, Act, Assert)

```python
def test_student_registration():
    # Arrange
    student_data = {"nis": "12345", "name": "John Doe"}
    
    # Act
    result = register_student(student_data)
    
    # Assert
    assert result.success is True
    assert result.student_id == "12345"
```

## Pull Request Process

### Before Submitting

1. **Update your branch**
   ```bash
   git fetch upstream
   git rebase upstream/main
   ```

2. **Run tests**
   ```bash
   pytest tests/
   ```

3. **Check code style**
   ```bash
   flake8 src/
   black src/  # Auto-format
   ```

4. **Update documentation**
   - Update README if needed
   - Add docstrings
   - Update CHANGELOG

### Submitting PR

1. **Push to your fork**
   ```bash
   git push origin feature/your-feature-name
   ```

2. **Create Pull Request**
   - Use descriptive title
   - Reference related issues
   - Describe changes made
   - Add screenshots if UI changes

3. **PR Template**
   ```markdown
   ## Description
   Brief description of changes
   
   ## Type of Change
   - [ ] Bug fix
   - [ ] New feature
   - [ ] Documentation update
   - [ ] Performance improvement
   
   ## Testing
   - [ ] Tests pass locally
   - [ ] Added new tests
   - [ ] Updated documentation
   
   ## Related Issues
   Fixes #123
   
   ## Screenshots (if applicable)
   ```

### Review Process

- Maintainers will review your PR
- Address feedback and comments
- Make requested changes
- Once approved, PR will be merged

## Reporting Bugs

### Before Reporting

1. Check existing issues
2. Try latest version
3. Search documentation

### Bug Report Template

```markdown
**Describe the bug**
Clear description of the bug

**To Reproduce**
Steps to reproduce:
1. Go to '...'
2. Click on '...'
3. See error

**Expected behavior**
What you expected to happen

**Screenshots**
If applicable

**Environment:**
- OS: [e.g., Windows 10]
- Python version: [e.g., 3.9]
- FASS version: [e.g., 1.0.0]

**Additional context**
Any other relevant information
```

## Suggesting Features

### Feature Request Template

```markdown
**Is your feature request related to a problem?**
Clear description of the problem

**Describe the solution you'd like**
Clear description of desired solution

**Describe alternatives you've considered**
Alternative solutions or features

**Additional context**
Mockups, examples, etc.
```

## Development Workflow

### Branch Naming

- `feature/description` - New features
- `bugfix/description` - Bug fixes
- `docs/description` - Documentation
- `refactor/description` - Code refactoring
- `test/description` - Test additions

### Commit Messages

Follow [Conventional Commits](https://www.conventionalcommits.org/):

```
type(scope): subject

body (optional)

footer (optional)
```

**Types:**
- `feat`: New feature
- `fix`: Bug fix
- `docs`: Documentation
- `style`: Formatting
- `refactor`: Code restructuring
- `test`: Tests
- `chore`: Maintenance

**Examples:**
```
feat(recognition): add liveness detection
fix(dashboard): correct attendance count display
docs(readme): update installation instructions
```

## Project Structure

```
src/
├── models/         # Data models
├── repositories/   # Data access
├── services/       # Business logic
├── utils/          # Utilities
└── ui/            # User interfaces
```

When adding new code:
- Place in appropriate folder
- Follow existing patterns
- Add tests
- Update documentation

## Questions?

- Open an issue for questions
- Check documentation first
- Be specific and provide context

## Recognition

Contributors will be:
- Listed in CONTRIBUTORS.md
- Mentioned in release notes
- Credited in documentation

Thank you for contributing to FASS! 🎉
