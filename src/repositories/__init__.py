"""Data access layer for FASS"""
from src.repositories.student_repository import StudentRepository
from src.repositories.attendance_repository import AttendanceRepository
from src.repositories.encoding_repository import EncodingRepository
from src.repositories.user_repository import UserRepository

__all__ = ['StudentRepository', 'AttendanceRepository', 'EncodingRepository', 'UserRepository']
