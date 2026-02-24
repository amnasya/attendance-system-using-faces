"""Registration UI for student registration with facial capture"""

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import cv2
from PIL import Image, ImageTk
import threading
import logging
import time
from typing import Optional
from datetime import datetime

from src.services.registration_service import RegistrationService
from src.repositories.student_repository import StudentRepository
from src.repositories.encoding_repository import EncodingRepository
from src.models.student import Student


logger = logging.getLogger(__name__)


class RegistrationUI:
    """Tkinter-based UI for student registration"""
    
    def __init__(self, root: Optional[tk.Tk] = None):
        """
        Initialize registration UI
        
        Args:
            root: Tkinter root window (creates new if None)
        """
        self.root = root or tk.Tk()
        self.root.title("FASS - Student Registration")
        self.root.geometry("1000x700")
        
        # Services
        self.registration_service = RegistrationService()
        self.student_repo = StudentRepository()
        self.encoding_repo = EncodingRepository()
        
        # UI state
        self.is_capturing = False
        self.capture_thread: Optional[threading.Thread] = None
        self.current_frame = None
        self.captured_count = 0
        self.target_images = 10
        self.debug_logs = []  # Store debug logs
        
        # Setup UI
        self._setup_ui()
        
        # Load student list
        self._refresh_student_list()
        
        logger.info("RegistrationUI initialized")
    
    def _setup_ui(self):
        """Setup the UI components"""
        # Create main container with two columns
        main_frame = ttk.Frame(self.root, padding="10")
        main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Configure grid weights
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(0, weight=1)
        main_frame.columnconfigure(0, weight=1)
        main_frame.columnconfigure(1, weight=2)
        main_frame.rowconfigure(0, weight=1)
        
        # Left panel - Registration form
        self._setup_registration_panel(main_frame)
        
        # Right panel - Student list
        self._setup_student_list_panel(main_frame)
    
    def _setup_registration_panel(self, parent):
        """Setup registration form panel"""
        panel = ttk.LabelFrame(parent, text="Register New Student", padding="10")
        panel.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(0, 5))
        
        # Input fields
        ttk.Label(panel, text="Student Name:").grid(row=0, column=0, sticky=tk.W, pady=5)
        self.name_entry = ttk.Entry(panel, width=30)
        self.name_entry.grid(row=0, column=1, sticky=(tk.W, tk.E), pady=5)
        
        ttk.Label(panel, text="NIS:").grid(row=1, column=0, sticky=tk.W, pady=5)
        self.nis_entry = ttk.Entry(panel, width=30)
        self.nis_entry.grid(row=1, column=1, sticky=(tk.W, tk.E), pady=5)
        
        ttk.Label(panel, text="Class:").grid(row=2, column=0, sticky=tk.W, pady=5)
        self.class_entry = ttk.Entry(panel, width=30)
        self.class_entry.grid(row=2, column=1, sticky=(tk.W, tk.E), pady=5)
        
        # Camera preview
        ttk.Label(panel, text="Camera Preview:").grid(row=3, column=0, columnspan=2, sticky=tk.W, pady=(10, 5))
        
        self.camera_label = ttk.Label(panel, text="Camera not active", relief=tk.SUNKEN, anchor=tk.CENTER)
        self.camera_label.grid(row=4, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), pady=5)
        self.camera_label.configure(background='gray')
        
        # Progress bar
        self.progress_label = ttk.Label(panel, text="Ready to capture")
        self.progress_label.grid(row=5, column=0, columnspan=2, sticky=tk.W, pady=5)
        
        self.progress_bar = ttk.Progressbar(panel, mode='determinate', maximum=10)
        self.progress_bar.grid(row=6, column=0, columnspan=2, sticky=(tk.W, tk.E), pady=5)
        
        # Buttons
        button_frame = ttk.Frame(panel)
        button_frame.grid(row=7, column=0, columnspan=2, pady=10)
        
        self.capture_button = ttk.Button(button_frame, text="Start Capture", command=self._start_capture)
        self.capture_button.grid(row=0, column=0, padx=5)
        
        self.register_button = ttk.Button(button_frame, text="Register Student", command=self._register_student, state=tk.DISABLED)
        self.register_button.grid(row=0, column=1, padx=5)
        
        self.clear_button = ttk.Button(button_frame, text="Clear Form", command=self._clear_form)
        self.clear_button.grid(row=0, column=2, padx=5)
        
        # Debug log area
        ttk.Label(panel, text="Debug Log:").grid(row=8, column=0, columnspan=2, sticky=tk.W, pady=(10, 5))
        
        log_frame = ttk.Frame(panel)
        log_frame.grid(row=9, column=0, columnspan=2, sticky=(tk.W, tk.E, tk.N, tk.S), pady=5)
        
        # Scrollbar for log
        log_scrollbar = ttk.Scrollbar(log_frame, orient=tk.VERTICAL)
        log_scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        
        # Text widget for log
        self.debug_text = tk.Text(log_frame, height=8, wrap=tk.WORD, yscrollcommand=log_scrollbar.set, state=tk.DISABLED)
        self.debug_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        log_scrollbar.config(command=self.debug_text.yview)
        
        log_frame.columnconfigure(0, weight=1)
        log_frame.rowconfigure(0, weight=1)
        
        # Copy log button
        self.copy_log_button = ttk.Button(panel, text="Copy Debug Log", command=self._copy_debug_log)
        self.copy_log_button.grid(row=10, column=0, columnspan=2, pady=5)
        
        # Configure grid weights for camera preview and log
        panel.rowconfigure(4, weight=2)
        panel.rowconfigure(9, weight=1)
        panel.columnconfigure(1, weight=1)
    
    def _setup_student_list_panel(self, parent):
        """Setup student list panel"""
        panel = ttk.LabelFrame(parent, text="Registered Students", padding="10")
        panel.grid(row=0, column=1, sticky=(tk.W, tk.E, tk.N, tk.S), padx=(5, 0))
        
        # Search bar
        search_frame = ttk.Frame(panel)
        search_frame.grid(row=0, column=0, sticky=(tk.W, tk.E), pady=(0, 10))
        
        ttk.Label(search_frame, text="Search:").grid(row=0, column=0, padx=(0, 5))
        self.search_entry = ttk.Entry(search_frame, width=30)
        self.search_entry.grid(row=0, column=1, sticky=(tk.W, tk.E))
        self.search_entry.bind('<KeyRelease>', lambda e: self._filter_student_list())
        
        ttk.Button(search_frame, text="Refresh", command=self._refresh_student_list).grid(row=0, column=2, padx=5)
        
        search_frame.columnconfigure(1, weight=1)
        
        # Student list (Treeview)
        list_frame = ttk.Frame(panel)
        list_frame.grid(row=1, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        
        # Scrollbar
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL)
        scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
        
        # Treeview
        self.student_tree = ttk.Treeview(list_frame, columns=('NIS', 'Name', 'Class', 'Encodings'), 
                                         show='headings', yscrollcommand=scrollbar.set)
        self.student_tree.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
        scrollbar.config(command=self.student_tree.yview)
        
        # Configure columns
        self.student_tree.heading('NIS', text='NIS')
        self.student_tree.heading('Name', text='Name')
        self.student_tree.heading('Class', text='Class')
        self.student_tree.heading('Encodings', text='Encodings')
        
        self.student_tree.column('NIS', width=100)
        self.student_tree.column('Name', width=150)
        self.student_tree.column('Class', width=80)
        self.student_tree.column('Encodings', width=80)
        
        # Configure grid weights
        list_frame.rowconfigure(0, weight=1)
        list_frame.columnconfigure(0, weight=1)
        
        # Action buttons
        action_frame = ttk.Frame(panel)
        action_frame.grid(row=2, column=0, pady=10)
        
        ttk.Button(action_frame, text="Update Student", command=self._update_student).grid(row=0, column=0, padx=5)
        ttk.Button(action_frame, text="Delete Student", command=self._delete_student).grid(row=0, column=1, padx=5)
        
        # Configure grid weights
        panel.rowconfigure(1, weight=1)
        panel.columnconfigure(0, weight=1)
    
    def _add_debug_log(self, message: str):
        """Add message to debug log"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        log_entry = f"[{timestamp}] {message}"
        self.debug_logs.append(log_entry)
        
        # Update text widget
        self.debug_text.config(state=tk.NORMAL)
        self.debug_text.insert(tk.END, log_entry + "\n")
        self.debug_text.see(tk.END)
        self.debug_text.config(state=tk.DISABLED)
    
    def _copy_debug_log(self):
        """Copy debug log to clipboard"""
        log_content = "\n".join(self.debug_logs)
        self.root.clipboard_clear()
        self.root.clipboard_append(log_content)
        messagebox.showinfo("Success", "Debug log copied to clipboard!")
    
    def _start_capture(self):
        """Start capturing facial images"""
        # Clear previous debug logs
        self.debug_logs = []
        self.debug_text.config(state=tk.NORMAL)
        self.debug_text.delete(1.0, tk.END)
        self.debug_text.config(state=tk.DISABLED)
        
        # Validate input
        name = self.name_entry.get().strip()
        nis = self.nis_entry.get().strip()
        class_name = self.class_entry.get().strip()
        
        self._add_debug_log(f"Starting capture for: Name={name}, NIS={nis}, Class={class_name}")
        
        if not name or not nis or not class_name:
            self._add_debug_log("ERROR: All fields must be filled")
            messagebox.showerror("Error", "Please fill in all fields")
            return
        
        # Validate data
        is_valid, error_msg = self.registration_service.validate_student_data(name, nis, class_name)
        if not is_valid:
            self._add_debug_log(f"ERROR: Validation failed - {error_msg}")
            messagebox.showerror("Validation Error", error_msg)
            return
        
        self._add_debug_log("Validation passed")
        
        # Start capture
        self.is_capturing = True
        self.captured_count = 0
        self.progress_bar['value'] = 0
        self.progress_label.config(text=f"Capturing: 0/{self.target_images}")
        
        self.capture_button.config(state=tk.DISABLED)
        self.register_button.config(state=tk.DISABLED)
        
        self._add_debug_log("Starting capture thread...")
        
        # Start capture thread
        self.capture_thread = threading.Thread(target=self._capture_loop, daemon=True)
        self.capture_thread.start()
    
    def _capture_loop(self):
        """Capture loop running in separate thread"""
        try:
            self.root.after(0, lambda: self._add_debug_log("Capture loop started"))
            
            # Initialize camera
            if not self.registration_service.camera_manager.is_initialized():
                self.root.after(0, lambda: self._add_debug_log("Initializing camera..."))
                if not self.registration_service.camera_manager.initialize():
                    self.root.after(0, lambda: self._add_debug_log("ERROR: Failed to initialize camera"))
                    self.root.after(0, lambda: messagebox.showerror("Error", "Failed to initialize camera"))
                    self.root.after(0, self._stop_capture)
                    return
                self.root.after(0, lambda: self._add_debug_log("Camera initialized successfully"))
            
            # Start preview update loop
            self._update_preview()
            
            self.root.after(0, lambda: self._add_debug_log(f"Starting image capture (target: {self.target_images} images)"))
            
            # Capture images with live preview
            captured_images = []
            attempts = 0
            max_attempts = self.target_images * 5
            
            while len(captured_images) < self.target_images and attempts < max_attempts and self.is_capturing:
                attempts += 1
                
                # Capture frame
                frame = self.registration_service.camera_manager.capture_frame()
                if frame is None:
                    logger.warning(f"Failed to capture frame (attempt {attempts})")
                    if attempts % 10 == 0:  # Log every 10 failed attempts
                        self.root.after(0, lambda a=attempts: self._add_debug_log(f"Failed to capture frame (attempt {a})"))
                    continue
                
                # Preprocess frame (convert to RGB)
                rgb_frame = self.registration_service.camera_manager.preprocess_frame(frame, convert_to_rgb=True)
                
                # Detect faces
                face_locations = self.registration_service.face_detector.detect_faces(rgb_frame)
                
                # Draw rectangles on frame for preview
                display_frame = frame.copy()
                
                # Select largest face if multiple detected
                selected_face = None
                if face_locations:
                    if len(face_locations) > 1:
                        # Find largest face (by area)
                        # face_locations format: (x, y, w, h)
                        largest_face = max(face_locations, key=lambda f: f[2] * f[3])
                        selected_face = largest_face
                        logger.debug(f"Multiple faces detected (attempt {attempts}), using largest face")
                        if attempts % 20 == 0:  # Log every 20 attempts
                            self.root.after(0, lambda a=attempts, n=len(face_locations): self._add_debug_log(f"Multiple faces detected ({n} faces) at attempt {a}, using largest"))
                        
                        # Draw all faces in yellow
                        for (x, y, w, h) in face_locations:
                            cv2.rectangle(display_frame, (x, y), (x+w, y+h), (0, 255, 255), 1)
                        
                        # Draw selected face in green
                        x, y, w, h = selected_face
                        cv2.rectangle(display_frame, (x, y), (x+w, y+h), (0, 255, 0), 3)
                        cv2.putText(display_frame, "MAIN", (x, y-10), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
                    else:
                        # Single face - use it
                        selected_face = face_locations[0]
                        x, y, w, h = selected_face
                        cv2.rectangle(display_frame, (x, y), (x+w, y+h), (0, 255, 0), 2)
                
                # Update current frame for preview
                self.current_frame = display_frame
                
                if not selected_face:
                    logger.debug(f"No face detected (attempt {attempts})")
                    if attempts % 20 == 0:  # Log every 20 failed attempts
                        self.root.after(0, lambda a=attempts: self._add_debug_log(f"No face detected at attempt {a}"))
                    continue
                
                # Check image quality (more lenient - only check size)
                x, y, w, h = selected_face
                min_face_size = 50
                if min(w, h) < min_face_size:
                    logger.debug(f"Face too small: {min(w, h)} < {min_face_size} (attempt {attempts})")
                    if attempts % 20 == 0:  # Log every 20 failed attempts
                        self.root.after(0, lambda a=attempts, s=min(w, h): self._add_debug_log(f"Face too small ({s}px) at attempt {a}, minimum is {min_face_size}px"))
                    continue
                
                # Good quality image - add to collection
                captured_images.append(rgb_frame)
                self.captured_count = len(captured_images)
                logger.info(f"Captured image {len(captured_images)}/{self.target_images}")
                
                # Log successful capture
                self.root.after(0, lambda count=len(captured_images), a=attempts: self._add_debug_log(f"✓ Captured image {count}/{self.target_images} (attempt {a})"))
                
                # Update progress
                self.root.after(0, lambda count=len(captured_images): self.progress_bar.config(value=count))
                self.root.after(0, lambda count=len(captured_images): self.progress_label.config(text=f"Capturing: {count}/{self.target_images}"))
                
                # Small delay between captures
                time.sleep(0.2)
            
            if len(captured_images) < self.target_images:
                error_msg = f"Only captured {len(captured_images)}/{self.target_images} images after {attempts} attempts"
                logger.warning(error_msg)
                self.root.after(0, lambda: self._add_debug_log(f"WARNING: {error_msg}"))
                self.root.after(0, lambda: messagebox.showwarning("Warning", error_msg))
            
            if captured_images:
                # Store captured images
                self.captured_images = captured_images
                self.root.after(0, lambda: self._add_debug_log(f"Generating encodings from {len(captured_images)} images..."))
                self.root.after(0, lambda: self.progress_label.config(text=f"Captured {len(captured_images)} images. Generating encodings..."))
                
                # Generate encodings from captured images
                encodings = []
                for i, image in enumerate(captured_images):
                    face_locations = self.registration_service.face_detector.detect_faces(image)
                    
                    if not face_locations:
                        logger.warning(f"No face in captured image {i+1}")
                        self.root.after(0, lambda idx=i: self._add_debug_log(f"WARNING: No face detected in captured image {idx+1}"))
                        continue
                    
                    # Use largest face if multiple detected
                    # face_locations format: (x, y, w, h)
                    if len(face_locations) > 1:
                        face_location = max(face_locations, key=lambda f: f[2] * f[3])
                        self.root.after(0, lambda idx=i, n=len(face_locations): self._add_debug_log(f"Image {idx+1}: {n} faces detected, using largest"))
                    else:
                        face_location = face_locations[0]
                    
                    # Generate encoding
                    encoding = self.registration_service.face_detector.generate_encoding(image, face_location)
                    if encoding is not None:
                        encodings.append(encoding)
                        self.root.after(0, lambda idx=i: self._add_debug_log(f"✓ Generated encoding from image {idx+1}"))
                    else:
                        self.root.after(0, lambda idx=i: self._add_debug_log(f"ERROR: Failed to generate encoding from image {idx+1}"))
                
                error_msg = "" if encodings else "Failed to generate encodings"
                
                if error_msg:
                    self.root.after(0, lambda: self._add_debug_log(f"ERROR: {error_msg}"))
                    self.root.after(0, lambda: messagebox.showerror("Error", error_msg))
                    self.root.after(0, self._stop_capture)
                    return
                
                if encodings:
                    # Store encodings
                    self.captured_encodings = encodings
                    self.root.after(0, lambda: self._add_debug_log(f"✓ Successfully generated {len(encodings)} encodings"))
                    self.root.after(0, lambda: self.progress_label.config(text=f"Ready to register with {len(encodings)} encodings"))
                    self.root.after(0, lambda: self.register_button.config(state=tk.NORMAL))
                else:
                    self.root.after(0, lambda: self._add_debug_log("ERROR: Failed to generate any encodings"))
                    self.root.after(0, lambda: messagebox.showerror("Error", "Failed to generate encodings"))
            else:
                self.root.after(0, lambda: self._add_debug_log("ERROR: Failed to capture any images"))
                self.root.after(0, lambda: messagebox.showerror("Error", "Failed to capture images"))
            
            self.root.after(0, self._stop_capture)
            
        except Exception as e:
            logger.error(f"Error in capture loop: {e}", exc_info=True)
            import traceback
            error_details = traceback.format_exc()
            self.root.after(0, lambda: self._add_debug_log(f"ERROR: Exception in capture loop: {e}"))
            self.root.after(0, lambda: self._add_debug_log(f"Traceback:\n{error_details}"))
            self.root.after(0, lambda: messagebox.showerror("Error", f"Capture failed: {e}\n\nCheck debug log for details."))
            self.root.after(0, self._stop_capture)
    
    def _update_preview(self):
        """Update camera preview in UI"""
        if self.is_capturing and self.current_frame is not None:
            try:
                # Convert frame to PhotoImage
                frame_rgb = cv2.cvtColor(self.current_frame, cv2.COLOR_BGR2RGB)
                
                # Resize to fit preview area (maintain aspect ratio)
                preview_height = 300
                h, w = frame_rgb.shape[:2]
                aspect_ratio = w / h
                preview_width = int(preview_height * aspect_ratio)
                
                frame_resized = cv2.resize(frame_rgb, (preview_width, preview_height))
                
                # Convert to PIL Image
                img = Image.fromarray(frame_resized)
                photo = ImageTk.PhotoImage(image=img)
                
                # Update label
                self.camera_label.config(image=photo, text='')
                self.camera_label.image = photo  # Keep a reference
                
            except Exception as e:
                logger.error(f"Error updating preview: {e}")
        
        # Schedule next update if still capturing
        if self.is_capturing:
            self.root.after(30, self._update_preview)
    
    def _stop_capture(self):
        """Stop capture and update UI"""
        self.is_capturing = False
        self.current_frame = None
        self.capture_button.config(state=tk.NORMAL)
        
        # Update camera preview to show "Camera not active"
        self.camera_label.config(image='', text="Camera not active")
    
    def _register_student(self):
        """Register the student with captured data"""
        if not hasattr(self, 'captured_encodings') or not self.captured_encodings:
            self._add_debug_log("ERROR: No encodings available for registration")
            messagebox.showerror("Error", "No encodings available. Please capture images first.")
            return
        
        name = self.name_entry.get().strip()
        nis = self.nis_entry.get().strip()
        class_name = self.class_entry.get().strip()
        
        self._add_debug_log(f"Attempting to register student: {name} (NIS: {nis}, Class: {class_name})")
        self._add_debug_log(f"Number of encodings: {len(self.captured_encodings)}")
        
        try:
            # Create student object
            student = Student(
                nis=nis,
                name=name,
                class_name=class_name,
                registered_date=datetime.now(),
                num_encodings=len(self.captured_encodings)
            )
            
            self._add_debug_log("Student object created, saving to database...")
            
            # Save student data
            success, error_msg = self.registration_service.save_student_data(student, self.captured_encodings)
            
            if success:
                self._add_debug_log(f"✓ Successfully registered {name}")
                messagebox.showinfo("Success", f"Successfully registered {name} with {len(self.captured_encodings)} face encodings")
                self._clear_form()
                self._refresh_student_list()
            else:
                self._add_debug_log(f"ERROR: Failed to register student - {error_msg}")
                messagebox.showerror("Error", f"Failed to register student: {error_msg}")
        
        except Exception as e:
            logger.error(f"Error registering student: {e}", exc_info=True)
            import traceback
            error_details = traceback.format_exc()
            self._add_debug_log(f"ERROR: Exception during registration: {e}")
            self._add_debug_log(f"Traceback:\n{error_details}")
            messagebox.showerror("Error", f"Registration failed: {e}\n\nCheck debug log for details.")
    
    def _clear_form(self):
        """Clear the registration form"""
        self.name_entry.delete(0, tk.END)
        self.nis_entry.delete(0, tk.END)
        self.class_entry.delete(0, tk.END)
        self.progress_bar['value'] = 0
        self.progress_label.config(text="Ready to capture")
        self.register_button.config(state=tk.DISABLED)
        self.camera_label.config(image='', text="Camera not active")
        
        # Clear captured data
        if hasattr(self, 'captured_images'):
            delattr(self, 'captured_images')
        if hasattr(self, 'captured_encodings'):
            delattr(self, 'captured_encodings')
    
    def _refresh_student_list(self):
        """Refresh the student list from database"""
        try:
            # Clear existing items
            for item in self.student_tree.get_children():
                self.student_tree.delete(item)
            
            # Get all students
            students = self.student_repo.get_all()
            
            # Add to treeview
            for student in students:
                self.student_tree.insert('', tk.END, values=(
                    student.nis,
                    student.name,
                    student.class_name,
                    student.num_encodings
                ))
            
            logger.info(f"Loaded {len(students)} students")
        
        except Exception as e:
            logger.error(f"Error refreshing student list: {e}")
            messagebox.showerror("Error", f"Failed to load students: {e}")
    
    def _filter_student_list(self):
        """Filter student list based on search query"""
        search_query = self.search_entry.get().strip().lower()
        
        try:
            # Clear existing items
            for item in self.student_tree.get_children():
                self.student_tree.delete(item)
            
            # Get all students
            students = self.student_repo.get_all()
            
            # Filter and add to treeview
            for student in students:
                if (search_query in student.name.lower() or 
                    search_query in student.nis.lower() or 
                    search_query in student.class_name.lower()):
                    self.student_tree.insert('', tk.END, values=(
                        student.nis,
                        student.name,
                        student.class_name,
                        student.num_encodings
                    ))
        
        except Exception as e:
            logger.error(f"Error filtering student list: {e}")
    
    def _update_student(self):
        """Update selected student"""
        selection = self.student_tree.selection()
        if not selection:
            messagebox.showwarning("Warning", "Please select a student to update")
            return
        
        # Get selected student data
        item = self.student_tree.item(selection[0])
        nis = item['values'][0]
        
        # Get student from database
        student = self.student_repo.get_by_nis(nis)
        if not student:
            messagebox.showerror("Error", "Student not found")
            return
        
        # Create update dialog
        dialog = tk.Toplevel(self.root)
        dialog.title(f"Update Student - {student.name}")
        dialog.geometry("400x200")
        dialog.transient(self.root)
        dialog.grab_set()
        
        # Input fields
        ttk.Label(dialog, text="Name:").grid(row=0, column=0, sticky=tk.W, padx=10, pady=10)
        name_entry = ttk.Entry(dialog, width=30)
        name_entry.insert(0, student.name)
        name_entry.grid(row=0, column=1, padx=10, pady=10)
        
        ttk.Label(dialog, text="Class:").grid(row=1, column=0, sticky=tk.W, padx=10, pady=10)
        class_entry = ttk.Entry(dialog, width=30)
        class_entry.insert(0, student.class_name)
        class_entry.grid(row=1, column=1, padx=10, pady=10)
        
        ttk.Label(dialog, text="NIS:").grid(row=2, column=0, sticky=tk.W, padx=10, pady=10)
        ttk.Label(dialog, text=student.nis).grid(row=2, column=1, sticky=tk.W, padx=10, pady=10)
        
        def save_update():
            new_name = name_entry.get().strip()
            new_class = class_entry.get().strip()
            
            if not new_name or not new_class:
                messagebox.showerror("Error", "Name and class cannot be empty")
                return
            
            try:
                student.name = new_name
                student.class_name = new_class
                
                if self.student_repo.update(student):
                    messagebox.showinfo("Success", "Student updated successfully")
                    dialog.destroy()
                    self._refresh_student_list()
                else:
                    messagebox.showerror("Error", "Failed to update student")
            
            except Exception as e:
                logger.error(f"Error updating student: {e}")
                messagebox.showerror("Error", f"Update failed: {e}")
        
        # Buttons
        button_frame = ttk.Frame(dialog)
        button_frame.grid(row=3, column=0, columnspan=2, pady=20)
        
        ttk.Button(button_frame, text="Save", command=save_update).grid(row=0, column=0, padx=5)
        ttk.Button(button_frame, text="Cancel", command=dialog.destroy).grid(row=0, column=1, padx=5)
    
    def _delete_student(self):
        """Delete selected student"""
        selection = self.student_tree.selection()
        if not selection:
            messagebox.showwarning("Warning", "Please select a student to delete")
            return
        
        # Get selected student data
        item = self.student_tree.item(selection[0])
        nis = item['values'][0]
        name = item['values'][1]
        
        # Confirm deletion
        if not messagebox.askyesno("Confirm Delete", f"Are you sure you want to delete {name} (NIS: {nis})?\n\nThis will remove all face encodings and cannot be undone."):
            return
        
        try:
            # Delete from database
            if self.student_repo.delete(nis):
                # Delete encodings
                self.encoding_repo.delete(nis)
                
                messagebox.showinfo("Success", f"Student {name} deleted successfully")
                self._refresh_student_list()
            else:
                messagebox.showerror("Error", "Failed to delete student")
        
        except Exception as e:
            logger.error(f"Error deleting student: {e}")
            messagebox.showerror("Error", f"Delete failed: {e}")
    
    def run(self):
        """Run the UI main loop"""
        try:
            self.root.mainloop()
        finally:
            # Cleanup
            self.registration_service.cleanup()
    
    def destroy(self):
        """Destroy the UI and cleanup resources"""
        self.registration_service.cleanup()
        self.root.destroy()


def main():
    """Main entry point for registration UI"""
    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Create and run UI
    ui = RegistrationUI()
    ui.run()


if __name__ == "__main__":
    main()
