# Changelog

All notable changes to the Face Attendance System for School (FASS) project.

## [Unreleased]

### Changed - 2026-02-24

#### Project Structure Reorganization
- **Reorganized project structure** for better maintainability and professionalism
- Moved all documentation files to `docs/` folder
- Moved all test scripts to `tools/` folder
- Moved all utility scripts to `scripts/` folder
- Root directory now contains only essential files

#### Face Detection Improvements
- **Improved face detection sensitivity** to fix "Faces detected: 0" issue
- Reduced `scaleFactor` from 1.1 to 1.05 for finer detection steps
- Reduced `minNeighbors` from 4 to 3 for more lenient detection
- Reduced `minSize` from (40,40) to (30,30) for smaller face detection
- Increased `maxSize` from (400,400) to (500,500) for larger face detection
- Added fallback detection with alternative Haar Cascade
- Relaxed aspect ratio validation from 0.6-1.4 to 0.5-2.0
- Removed 1-face limitation to allow multiple face detection

#### New Files
- `docs/PROJECT_STRUCTURE.md` - Project structure documentation
- `docs/CHANGELOG.md` - This file
- `docs/README.md` - Documentation index
- `scripts/README.md` - Scripts documentation
- `tools/README.md` - Tools documentation
- `START_HERE.txt` - Quick start guide in root
- `tools/quick_test_detection.py` - Quick 5-second detection test
- `tools/QUICK_TEST_DETECTION.bat` - Batch wrapper for quick test

#### Updated Files
- `README.md` - Updated with new project structure
- `src/utils/face_utils.py` - Improved detection parameters

### File Organization

#### Root Directory (Essential Files Only)
```
✓ main.py
✓ create_user.py
✓ create_user.bat
✓ install_dependencies.bat
✓ run.bat
✓ config.yaml
✓ requirements.txt
✓ README.md
✓ START_HERE.txt
✓ .gitignore
```

#### Documentation (docs/)
- All `.md` files (except README.md)
- All `.txt` files (except START_HERE.txt)
- User manuals, guides, troubleshooting, API docs

#### Testing Tools (tools/)
- All `test_*.py` and `test_*.bat` files
- All `debug_*.py` and `debug_*.bat` files
- All `quick_*.py` files
- All numbered batch files (1_*.bat, 2_*.bat, etc.)
- Quick test utilities

#### Utility Scripts (scripts/)
- All `check_*.py` and `check_*.bat` files
- All `verify_*.py` files
- All `clean_*.py` and `clean_*.bat` files
- All `reset_*.py` and `reset_*.bat` files
- All `install_*.bat` files (except install_dependencies.bat)
- All `fix_*.bat` files
- Health check and maintenance scripts

## Benefits of Changes

### Improved Organization
- Clean root directory with only essential files
- Clear separation between code, docs, tools, and scripts
- Professional project structure
- Easier navigation and maintenance

### Better Face Detection
- More reliable face detection in various conditions
- Reduced false negatives (missed faces)
- Better handling of different face sizes and angles
- Improved user experience

### Enhanced Documentation
- Centralized documentation in `docs/` folder
- Clear README files in each folder
- Better project structure documentation
- Easier to find information

## Migration Guide

If you have an older version:

1. **No code changes needed** - All functionality remains the same
2. **Update paths** if you have custom scripts referencing old locations:
   - Documentation: now in `docs/`
   - Test scripts: now in `tools/`
   - Utility scripts: now in `scripts/`
3. **Face detection** automatically improved - no configuration needed

## Backward Compatibility

- All existing functionality preserved
- Configuration files unchanged
- Database schema unchanged
- API interfaces unchanged
- Only file locations changed

## Future Plans

- [ ] Add more comprehensive testing tools
- [ ] Improve documentation with more examples
- [ ] Add video tutorials
- [ ] Enhance web dashboard UI
- [ ] Add mobile app support
- [ ] Implement cloud backup option

---

For detailed project structure, see [PROJECT_STRUCTURE.md](PROJECT_STRUCTURE.md)
