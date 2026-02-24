"""Property-based tests for report export completeness

Feature: face-attendance-system, Property 32: Report export completeness
Validates: Requirements 10.4
"""
import pytest
import tempfile
import os
import csv
from datetime import date, time, timedelta
from hypothesis import given, strategies as st, settings, assume
from pathlib import Path

from src.services.reporting_service import ReportingService


# Custom strategies for generating test data
@st.composite
def report_data_strategy(draw):
    """Generate random report data with all required fields"""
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
def test_report_export_has_all_required_fields(report_data):
    """
    Feature: face-attendance-system, Property 32: Report export completeness
    Validates: Requirements 10.4
    
    For any exported report, all required fields should be present:
    student name, NIS, class, total present days, total absent days,
    and attendance percentage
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
        
        # Parse CSV and check fields
        with open(filepath, 'r', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)
            fieldnames = reader.fieldnames
            
            # Required fields per requirements 10.4
            required_fields = {
                'nis',
                'name',
                'class_name',
                'total_present',
                'total_absent',
                'attendance_percentage'
            }
            
            # Verify: all required fields present
            assert required_fields.issubset(set(fieldnames)), \
                f"Missing required fields: {required_fields - set(fieldnames)}"
    
    finally:
        if os.path.exists(filepath):
            os.unlink(filepath)


@settings(max_examples=100, deadline=None)
@given(report_data=st.lists(report_data_strategy(), min_size=1, max_size=50))
def test_report_export_all_records_present(report_data):
    """
    Feature: face-attendance-system, Property 32: Report export completeness
    Validates: Requirements 10.4
    
    For any exported report, all records should be present in the CSV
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
        
        # Parse CSV
        parsed_data = []
        with open(filepath, 'r', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)
            for row in reader:
                parsed_data.append(row)
        
        # Verify: same number of records
        assert len(parsed_data) == len(report_data), \
            f"Exported {len(parsed_data)} records but expected {len(report_data)}"
    
    finally:
        if os.path.exists(filepath):
            os.unlink(filepath)


@settings(max_examples=100, deadline=None)
@given(report_data=st.lists(report_data_strategy(), min_size=1, max_size=50))
def test_report_export_field_values_complete(report_data):
    """
    Feature: face-attendance-system, Property 32: Report export completeness
    Validates: Requirements 10.4
    
    For any exported report, all field values should be present and non-empty
    for required fields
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
        
        # Parse CSV
        with open(filepath, 'r', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)
            for row in reader:
                # Verify: all required fields have values
                assert row['nis'], "NIS field is empty"
                assert row['name'], "Name field is empty"
                assert row['class_name'], "Class name field is empty"
                assert row['total_present'] is not None, "Total present field is missing"
                assert row['total_absent'] is not None, "Total absent field is missing"
                assert row['attendance_percentage'] is not None, "Attendance percentage field is missing"
    
    finally:
        if os.path.exists(filepath):
            os.unlink(filepath)


@settings(max_examples=100, deadline=None)
@given(report_data=st.lists(report_data_strategy(), min_size=1, max_size=50))
def test_report_export_numeric_fields_valid(report_data):
    """
    Feature: face-attendance-system, Property 32: Report export completeness
    Validates: Requirements 10.4
    
    For any exported report, numeric fields (total_present, total_absent,
    attendance_percentage) should be valid numbers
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
        
        # Parse CSV
        with open(filepath, 'r', encoding='utf-8') as csvfile:
            reader = csv.DictReader(csvfile)
            for row in reader:
                # Verify: numeric fields can be converted to numbers
                try:
                    total_present = int(row['total_present'])
                    total_absent = int(row['total_absent'])
                    attendance_percentage = float(row['attendance_percentage'])
                    
                    # Verify: values are non-negative
                    assert total_present >= 0, f"Total present {total_present} is negative"
                    assert total_absent >= 0, f"Total absent {total_absent} is negative"
                    assert 0.0 <= attendance_percentage <= 100.0, \
                        f"Attendance percentage {attendance_percentage} is out of range [0, 100]"
                except ValueError as e:
                    pytest.fail(f"Failed to parse numeric field: {e}")
    
    finally:
        if os.path.exists(filepath):
            os.unlink(filepath)
