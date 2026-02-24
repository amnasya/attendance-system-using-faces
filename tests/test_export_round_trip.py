"""Property-based tests for export round-trip

Feature: face-attendance-system, Property 16: Export round-trip
Validates: Requirements 4.4
"""
import pytest
import tempfile
import os
import csv
from datetime import date, time, timedelta
from hypothesis import given, strategies as st, settings, assume
from pathlib import Path

from src.models.attendance import Attendance
from src.services.reporting_service import ReportingService


# Custom strategies for generating test data
@st.composite
def report_data_strategy(draw):
    """Generate random report data"""
    nis = draw(st.text(min_size=5, max_size=10, alphabet=st.characters(whitelist_categories=('Nd',))))
    name = draw(st.text(min_size=3, max_size=50, alphabet=st.characters(whitelist_categories=('L', 'Zs'))))
    class_name = draw(st.sampled_from(['10A', '10B', '11A', '11B', '12A', '12B']))
    total_present = draw(st.integers(min_value=0, max_value=30))
    total_absent = draw(st.integers(min_value=0, max_value=30))
    total_days = total_present + total_absent
    attendance_percentage = round((total_present / total_days * 100) if total_days > 0 else 0.0, 2)
    
    return {
        'nis': nis,
        'name': name,
        'class_name': class_name,
        'total_present': total_present,
        'total_absent': total_absent,
        'attendance_percentage': attendance_percentage
    }


@settings(max_examples=100, deadline=None)
@given(report_data=st.lists(report_data_strategy(), min_size=1, max_size=50))
def test_export_round_trip_completeness(report_data):
    """
    Feature: face-attendance-system, Property 16: Export round-trip
    Validates: Requirements 4.4
    
    For any set of report data, exporting to CSV then parsing the CSV
    should return equivalent data (all records present).
    """
    # Setup
    service = ReportingService()
    
    # Create temporary file
    fd, filepath = tempfile.mkstemp(suffix='.csv')
    os.close(fd)
    
    try:
        # Export to CSV
        success = service.export_report(report_data, filepath)
        assert success, "Export failed"
        
        # Parse CSV back
        parsed_data = []
        with open(filepath, 'r', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)
            for row in reader:
                parsed_data.append(row)
        
        # Verify: same number of records
        assert len(parsed_data) == len(report_data), \
            f"Parsed {len(parsed_data)} records but expected {len(report_data)}"
        
        # Verify: all records present (by NIS)
        original_nis_set = {r['nis'] for r in report_data}
        parsed_nis_set = {r['nis'] for r in parsed_data}
        assert original_nis_set == parsed_nis_set, \
            f"NIS mismatch: original {original_nis_set}, parsed {parsed_nis_set}"
    
    finally:
        if os.path.exists(filepath):
            os.unlink(filepath)


@settings(max_examples=100, deadline=None)
@given(report_data=st.lists(report_data_strategy(), min_size=1, max_size=50))
def test_export_round_trip_field_values(report_data):
    """
    Feature: face-attendance-system, Property 16: Export round-trip
    Validates: Requirements 4.4
    
    For any set of report data, exporting to CSV then parsing the CSV
    should preserve all field values correctly.
    """
    # Setup
    service = ReportingService()
    
    # Create temporary file
    fd, filepath = tempfile.mkstemp(suffix='.csv')
    os.close(fd)
    
    try:
        # Export to CSV
        success = service.export_report(report_data, filepath)
        assert success, "Export failed"
        
        # Parse CSV back
        parsed_data = []
        with open(filepath, 'r', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)
            for row in reader:
                parsed_data.append(row)
        
        # Create lookup by NIS for comparison
        original_by_nis = {r['nis']: r for r in report_data}
        parsed_by_nis = {r['nis']: r for r in parsed_data}
        
        # Verify: all field values match
        for nis in original_by_nis:
            original = original_by_nis[nis]
            parsed = parsed_by_nis[nis]
            
            # Compare each field (CSV values are strings, so convert)
            assert parsed['nis'] == original['nis']
            assert parsed['name'] == original['name']
            assert parsed['class_name'] == original['class_name']
            assert int(parsed['total_present']) == original['total_present']
            assert int(parsed['total_absent']) == original['total_absent']
            assert float(parsed['attendance_percentage']) == original['attendance_percentage']
    
    finally:
        if os.path.exists(filepath):
            os.unlink(filepath)


@settings(max_examples=100, deadline=None)
@given(report_data=st.lists(report_data_strategy(), min_size=1, max_size=50))
def test_export_with_specific_fields(report_data):
    """
    Feature: face-attendance-system, Property 16: Export round-trip
    Validates: Requirements 4.4
    
    For any set of report data and specified fields, the exported CSV
    should contain only those fields.
    """
    # Setup
    service = ReportingService()
    
    # Create temporary file
    fd, filepath = tempfile.mkstemp(suffix='.csv')
    os.close(fd)
    
    try:
        # Export with specific fields
        include_fields = ['nis', 'name', 'attendance_percentage']
        success = service.export_report(report_data, filepath, include_fields=include_fields)
        assert success, "Export failed"
        
        # Parse CSV back
        with open(filepath, 'r', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)
            fieldnames = reader.fieldnames
            
            # Verify: only specified fields present
            assert set(fieldnames) == set(include_fields), \
                f"Fields mismatch: expected {include_fields}, got {fieldnames}"
    
    finally:
        if os.path.exists(filepath):
            os.unlink(filepath)


@settings(max_examples=100, deadline=None)
@given(report_data=st.lists(report_data_strategy(), min_size=1, max_size=50))
def test_export_creates_valid_csv(report_data):
    """
    Feature: face-attendance-system, Property 16: Export round-trip
    Validates: Requirements 4.4
    
    For any set of report data, the exported file should be a valid CSV
    that can be parsed without errors.
    """
    # Setup
    service = ReportingService()
    
    # Create temporary file
    fd, filepath = tempfile.mkstemp(suffix='.csv')
    os.close(fd)
    
    try:
        # Export to CSV
        success = service.export_report(report_data, filepath)
        assert success, "Export failed"
        
        # Verify: file exists
        assert os.path.exists(filepath), "CSV file not created"
        
        # Verify: can be parsed as CSV
        try:
            with open(filepath, 'r', encoding='utf-8') as csvfile:
                reader = csv.DictReader(csvfile)
                rows = list(reader)
                assert len(rows) > 0, "CSV is empty"
        except Exception as e:
            pytest.fail(f"Failed to parse CSV: {e}")
    
    finally:
        if os.path.exists(filepath):
            os.unlink(filepath)
