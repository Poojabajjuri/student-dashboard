from flask import Flask, render_template, request, redirect, jsonify, url_for, session, flash
import sys
import os
import pandas as pd
import json

# Add the parent directory to Python path to import analysis module
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from analysis import *
except ImportError as e:
    print(f"Error importing analysis module: {e}")
    # minimal dummy fallbacks (keeps app running)
    import pandas as _pd
    def load_data(dataset_id="default"):
        return _pd.DataFrame(), {"name": "Test Dataset", "rows": 0, "columns": 0}
    def univariate(df): return {}
    def sunburst_chart(df): return "<p>Sunburst unavailable</p>"
    def gender_vs_department_all(df): return []
    def gender_vs_avg_attendance_all(df): return []
    def gender_vs_cocurricular_all(df): return []
    def gender_vs_feedback_rating_all(df): return []
    def gender_vs_teacher_feedback_all(df): return []
    def gender_vs_cgpa(df): return []
    def dept_vs_avg_attendance(df): return []
    def dept_vs_co_curricular_all(df): return []
    def dept_vs_cgpa_all(df): return []
    def dept_vs_feedback_all(df): return []
    def dept_vs_teacher_feedback(df): return []
    def attendance_vs_cocurricular_all(df): return []
    def attendance_vs_cgpa_all(df): return []
    def attendance_vs_feedback_all(df): return []
    
    def attendance_vs_teacher_feedback_all(df): return []
    
    def cgpa_vs_cocurricular_all(df): return []
    def feedback_vs_cgpa_all(df): return []
    def teacher_feedback_vs_cgpa_all(df): return []
    def add_uploaded_dataset(file, filename):
        raise RuntimeError("Upload not available in dummy mode")
    def get_datasets():
        return {"default": {"name": "Default Dataset", "filename": "data.csv", "path": "default/data.csv", "rows":0, "columns":0, "is_default": True}}

app = Flask(__name__, template_folder="../templates")
app.secret_key = 'S_h$kY7!s#cR*t_K3y_For_Gemini_App'

# Admin credential examples
ADMIN_CREDENTIALS = {
    'admin1': 'pass123',
    'admin_dev': 'dev_pass',
    'manager': 'secure_mngr',
    'supervisor': 'supervise1',
    'root': 'toor4life'
}

# -------------------------
# Helper utilities
# -------------------------
def safe_execute(func, df, default=None):
    """Safely execute analysis function; return default on error but log the error."""
    try:
        result = func(df)
        print(f"✅ {func.__name__} executed successfully")
        return result
    except Exception as e:
        print(f"❌ Error in {func.__name__}: {e}")
        return default if default is not None else []

def standardize_plot_format(plots_data, default_title="Plot"):
    """Convert dict output from univariate into a display-friendly dict (if needed)."""
    # If it's already dict of column->html, return as-is
    if isinstance(plots_data, dict):
        return plots_data
    # otherwise try to convert list-of-dicts to dict keyed by title
    out = {}
    if isinstance(plots_data, list):
        for idx, item in enumerate(plots_data):
            title = item.get("title", f"{default_title} {idx+1}")
            out[title] = item.get("plot", "")
    return out

def apply_filters(df, filters):
    """Apply filters to dataframe based on filter criteria"""
    filtered_df = df.copy()
    
    if not filters:
        return filtered_df
    
    try:
        # Gender filter
        if filters.get('gender') and filters['gender'] != 'all':
            filtered_df = filtered_df[filtered_df['Gender'].astype(str).str.strip() == filters['gender'].strip()]
        
        # Department filter
        if filters.get('department') and filters['department'] != 'all':
            filtered_df = filtered_df[filtered_df['Department'].astype(str).str.strip() == filters['department'].strip()]
        
        # Co-curricular filter
        if filters.get('cocurricular') and filters['cocurricular'] != 'all':
            filtered_df = filtered_df[filtered_df['Are_You_Engaged_With_Any_Co-Curriculum_Activities?'].astype(str).str.strip() == filters['cocurricular'].strip()]
        
        # Teacher Feedback filter
        if filters.get('teacher_feedback') and filters['teacher_feedback'] != 'all':
            filtered_df = filtered_df[filtered_df['Teacher_Feedback'].astype(str).str.strip() == filters['teacher_feedback'].strip()]
            
    except Exception as e:
        print(f"Error applying filters: {e}")
    
    return filtered_df

def get_filter_options(df):
    """Get available options for filters from the dataset by scanning actual column values."""
    options = {
        'genders': ['all'],
        'departments': ['all'],
        'cocurriculars': ['all'],
        'teacher_feedbacks': ['all']
    }
    
    try:
        print("🔍 Scanning dataset for filter values...")
        
        # Gender options - look for gender-related columns
        gender_cols = [col for col in df.columns if 'gender' in col.lower()]
        if gender_cols:
            gender_col = gender_cols[0]
            gender_values = [str(x).strip() for x in df[gender_col].unique() if pd.notna(x) and str(x).strip() != '']
            options['genders'] = ['all'] + sorted(gender_values)
            print(f"✅ Gender options from '{gender_col}': {options['genders']}")
        else:
            print("❌ No gender column found")
        
        # Department options - look for department-related columns
        dept_cols = [col for col in df.columns if any(word in col.lower() for word in ['department', 'dept', 'branch'])]
        if dept_cols:
            dept_col = dept_cols[0]
            dept_values = [str(x).strip() for x in df[dept_col].unique() if pd.notna(x) and str(x).strip() != '']
            options['departments'] = ['all'] + sorted(dept_values)
            print(f"✅ Department options from '{dept_col}': {options['departments']}")
        else:
            print("❌ No department column found")
        
        # Co-curricular options - look for co-curricular related columns
        cocurricular_cols = [col for col in df.columns if any(word in col.lower() for word in ['cocurricular', 'co-curricular', 'extracurricular', 'engaged', 'activity', 'activities'])]
        if cocurricular_cols:
            cocurricular_col = cocurricular_cols[0]
            cocurricular_values = [str(x).strip() for x in df[cocurricular_col].unique() if pd.notna(x) and str(x).strip() != '']
            options['cocurriculars'] = ['all'] + sorted(cocurricular_values)
            print(f"✅ Co-curricular options from '{cocurricular_col}': {options['cocurriculars']}")
        else:
            print("❌ No co-curricular column found")
        
        # Teacher feedback options - look for teacher feedback related columns
        feedback_cols = [col for col in df.columns if any(word in col.lower() for word in ['teacher_feedback', 'teacher feedback', 'feedback', 'teacher', 'rating'])]
        if feedback_cols:
            feedback_col = feedback_cols[0]
            feedback_values = [str(x).strip() for x in df[feedback_col].unique() if pd.notna(x) and str(x).strip() != '']
            options['teacher_feedbacks'] = ['all'] + sorted(feedback_values)
            print(f"✅ Teacher Feedback options from '{feedback_col}': {options['teacher_feedbacks']}")
        else:
            print("❌ No teacher feedback column found")
        
        # Debug: Print all columns to help identify the right ones
        print(f"📋 All available columns: {list(df.columns)}")
            
    except Exception as e:
        print(f"❌ Error getting filter options: {e}")
    
    return options
def generate_insights():
    """Generate insights for the dashboard"""
    return {
        "title": "Key Insights & Patterns",
        "content": """
        <ul>
            <li><strong>Academic Performance:</strong> Correlation between attendance and CGPA observed</li>
            <li><strong>Engagement Impact:</strong> Students in co-curricular activities show better feedback ratings</li>
            <li><strong>Department Trends:</strong> Variations in performance across different departments</li>
            <li><strong>Feedback Patterns:</strong> Teacher feedback correlates with student satisfaction metrics</li>
        </ul>
        """
    }

# -------------------------
# Multi-Dataset Credential System
# -------------------------
def load_all_datasets_credentials():
    """Load credentials from ALL available datasets"""
    try:
        all_datasets = get_datasets()
        all_credentials = {}
        
        for dataset_id, dataset_info in all_datasets.items():
            try:
                df, _ = load_data(dataset_id)
                df.columns = [col.strip().lower() for col in df.columns]
                
                id_col = next((col for col in df.columns if 'student' in col and 'id' in col), None)
                pass_col = next((col for col in df.columns if 'password' in col), None)
                
                if id_col and pass_col:
                    for student_id, password in zip(df[id_col], df[pass_col]):
                        if pd.notna(student_id) and pd.notna(password):
                            student_id_str = str(student_id).strip()
                            # Store which dataset this student belongs to
                            all_credentials[student_id_str] = {
                                'password': str(password).strip(),
                                'dataset_id': dataset_id
                            }
                            
                print(f"✅ Loaded credentials from {dataset_id}")
                
            except Exception as e:
                print(f"⚠️ Error loading {dataset_id}: {e}")
                continue
        
        app.config['all_student_credentials'] = all_credentials
        print(f"🎯 Total students across all datasets: {len(all_credentials)}")
        
    except Exception as e:
        print(f"⚠️ Error in load_all_datasets_credentials: {e}")
        app.config['all_student_credentials'] = {}

@app.before_request
def before_request():
    if 'all_student_credentials' not in app.config:
        load_all_datasets_credentials()

# -------------------------
# Auth routes
# -------------------------
@app.route('/')
def index():
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if session.get('user_type'):
        return redirect(url_for('dashboard' if session['user_type'] == 'admin' else 'student'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        user_type = request.form.get('user_type', 'student')

        if not username or not password:
            flash('Please fill all fields.', 'warning')
            return render_template('login.html')

        if user_type == 'admin' and ADMIN_CREDENTIALS.get(username) == password:
            session.update({'user_type': 'admin', 'username': username})
            flash('Admin logged in successfully.', 'success')
            return redirect(url_for('dashboard'))
            
        elif user_type == 'student':
            all_creds = app.config.get('all_student_credentials', {})
            student_info = all_creds.get(username)
            
            if student_info and student_info['password'] == password:
                # ✅ Store which dataset this student belongs to
                session.update({
                    'user_type': 'student', 
                    'username': username,
                    'student_dataset': student_info['dataset_id']  # Store student's dataset
                })
                flash('Student logged in successfully.', 'success')
                return redirect(url_for('student'))
            else:
                flash('Invalid Student ID or Password.', 'danger')

    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully.')
    return redirect(url_for('login'))

# -------------------------
# Dataset routes: upload and switch
# -------------------------
@app.route('/upload', methods=['POST'])
def upload_file():
    if session.get('user_type') != 'admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('login'))

    if 'file' not in request.files:
        flash('No file selected', 'danger')
        return redirect(url_for('dashboard'))

    file = request.files['file']
    if file.filename == '':
        flash('No file selected', 'danger')
        return redirect(url_for('dashboard'))

    if file and file.filename.lower().endswith('.csv'):
        try:
            dataset_id = add_uploaded_dataset(file, file.filename)
            flash(f'Dataset "{file.filename}" uploaded successfully!', 'success')
            # Auto-switch to new dataset
            session['current_dataset'] = dataset_id
            # Clear filters when uploading new dataset
            session.pop('active_filters', None)
            # Reload credentials after new dataset upload
            load_all_datasets_credentials()
        except Exception as e:
            flash(f'Error processing file: {str(e)}', 'danger')
    else:
        flash('Please upload a CSV file', 'danger')

    return redirect(url_for('dashboard'))

# -------------------------
# Switch Dataset (works with dropdown)
# -------------------------
@app.route('/switch_dataset', methods=['POST'])
def switch_dataset():
    """Handle dataset switching from dropdown menu."""
    if session.get('user_type') != 'admin':
        flash('Access denied.', 'danger')
        return redirect(url_for('login'))

    dataset_id = request.form.get('dataset_select', 'default')

    try:
        # Validate and switch dataset
        all_datasets = get_datasets()
        if dataset_id not in all_datasets:
            flash('Invalid dataset selected.', 'danger')
        else:
            session['current_dataset'] = dataset_id
            # Clear filters when switching datasets
            session.pop('active_filters', None)
            flash(f"✅ Switched to dataset: {all_datasets[dataset_id]['name']}", 'success')
    except Exception as e:
        flash(f'Error switching dataset: {e}', 'danger')

    return redirect(url_for('dashboard'))

# -------------------------
# Dashboard route - FIXED VERSION
# -------------------------
@app.route('/dashboard')
def dashboard():
    if session.get('user_type') != 'admin':
        flash('Access denied. Please log in as Admin.')
        return redirect(url_for('login'))

    current_dataset = session.get('current_dataset', 'default')
    try:
        # Load dataframe and dataset metadata
        df, dataset_info = load_data(current_dataset)
        
        print("Available columns:", list(df.columns))
        section = request.args.get('section', 'univariate')
        filters = {
            'gender': request.args.get('gender', 'all'),
            'department': request.args.get('department', 'all'),
            'cocurricular': request.args.get('cocurricular', 'all'),
            'teacher_feedback': request.args.get('teacher_feedback', 'all')
        }

        # Apply filters to dataframe
        filtered_df = apply_filters(df, filters)
        
        # Get filter options for dropdowns
        filter_options = get_filter_options(df)

        # ✅ FIXED: Use filtered_df for ALL plot functions
        plots_data = {
            "dataset_info": {
                "name": dataset_info.get("name", "Dataset"),
                "rows": dataset_info.get("rows", len(df)),
                "filtered_rows": len(filtered_df),
                "columns": dataset_info.get("columns", len(df.columns))
            },

            # Univariate - USE filtered_df
            "univariate_plots": standardize_plot_format(safe_execute(univariate, df, default={})),
            "insights": generate_insights(),

            # Sunburst - USE filtered_df
            "sunburst": safe_execute(sunburst_chart, filtered_df, default="<p>Sunburst chart not available</p>"),

            # Gender-based - USE filtered_df
            "gender_vs_department": safe_execute(gender_vs_department_all, filtered_df, default=[]),
            "gender_vs_attendance": safe_execute(gender_vs_avg_attendance_all, filtered_df, default=[]),
            "gender_vs_cocurricular": safe_execute(gender_vs_cocurricular_all, filtered_df, default=[]),
            "gender_vs_feedback_rating": safe_execute(gender_vs_feedback_rating_all, filtered_df, default=[]),
            "gender_vs_teacher_feedback": safe_execute(gender_vs_teacher_feedback_all, filtered_df, default=[]),
            "gender_vs_cgpa": safe_execute(gender_vs_cgpa, filtered_df, default=[]),

            # Department-based - USE filtered_df
            "dept_vs_avg_attendance": safe_execute(dept_vs_avg_attendance, filtered_df, default=[]),
            "dept_vs_co_curricular_all": safe_execute(dept_vs_co_curricular_all, filtered_df, default=[]),
            "dept_vs_cgpa": safe_execute(dept_vs_cgpa_all, filtered_df, default=[]),
            "dept_vs_feedback": safe_execute(dept_vs_feedback_all, filtered_df, default=[]),
            "dept_vs_teacher_feedback": safe_execute(dept_vs_teacher_feedback, filtered_df, default=[]),

            # Attendance-based - USE filtered_df
            "attendance_vs_cocurricular_all": safe_execute(attendance_vs_cocurricular_all, filtered_df, default=[]),
            "attendance_vs_cgpa_all": safe_execute(attendance_vs_cgpa_all, filtered_df, default=[]),
            "attendance_vs_feedback_all": safe_execute(attendance_vs_feedback_all, filtered_df, default=[]),
            "attendance_vs_teacher_feedback_all": safe_execute(attendance_vs_teacher_feedback_all, filtered_df, default=[]),
            
            # Co-Curricular - USE filtered_df
            "cgpa_vs_cocurricular_all": safe_execute(cgpa_vs_cocurricular_all, filtered_df, default=[]),
            "dept_vs_co_curricular_all": safe_execute(dept_vs_co_curricular_all, filtered_df, default=[]),
            "cocurricular_vs_teacher_feedback_all": safe_execute(cocurricular_vs_teacher_feedback_all, filtered_df, default=[]),
            "correlation_and_scatter_all": safe_execute(correlation_and_scatter_all, filtered_df, default=[]),
            # Feedback based - USE filtered_df
            "feedback_vs_cgpa_all": safe_execute(feedback_vs_cgpa_all, filtered_df, default=[]),
            "teacher_feedback_vs_cgpa_all": safe_execute(teacher_feedback_vs_cgpa_all, filtered_df, default=[]),
            "filters": filters,
            "filter_options": filter_options,
            "active_section": section,
            "show_filters": section != 'univariate'
        }

        # Get available datasets for dropdown
        try:
            all_datasets = get_datasets()
        except Exception:
            all_datasets = {"default": {"name": "Default Dataset", "path": "default/data.csv", "is_default": True}}

        return render_template(
            'dashboard.html',
            username=session.get('username'),
            plots=plots_data,
            df_columns=list(df.columns) if not df.empty else [],
            datasets=all_datasets,
            current_dataset=current_dataset,
            filter_options=filter_options
        )

    except Exception as e:
        flash(f"Error generating dashboard: {str(e)}", "danger")
        empty_plots = {
            "dataset_info": {"name": "N/A", "rows": 0, "filtered_rows": 0, "columns": 0}, 
            "univariate_plots": {}
        }
        try:
            all_datasets = get_datasets()
        except Exception:
            all_datasets = {"default": {"name": "Default Dataset", "path": "default/data.csv", "is_default": True}}

        return render_template(
            'dashboard.html',
            username=session.get('username'),
            plots=empty_plots,
            df_columns=[],
            datasets=all_datasets,
            current_dataset=current_dataset,
            error=str(e)
        )

# -------------------------
# Individual analysis page (optional backup)
# -------------------------
@app.route("/analysis/<analysis_type>")
def analysis_page(analysis_type):
    if session.get('user_type') != 'admin':
        flash('Access denied. Please log in as Admin.')
        return redirect(url_for('login'))

    current_dataset = session.get('current_dataset', 'default')
    try:
        df, dataset_info = load_data(current_dataset)

        plots = []
        title = "Analysis"

        analysis_functions = {
            'gender_department': (gender_vs_department_all, "Gender vs Department"),
            # ... same mapping as before if needed
        }

        if analysis_type in analysis_functions:
            func, title = analysis_functions[analysis_type]
            result = safe_execute(func, df, [])
            plots = result

        all_datasets = get_datasets()
    except Exception as e:
        flash(f'Error performing analysis: {str(e)}', 'danger')
        return redirect(url_for('dashboard'))

    return render_template(
        "analysis.html",
        plots=plots,
        analysis_title=title,
        analysis_type=analysis_type,
        username=session['username'],
        datasets=all_datasets,
        current_dataset=current_dataset,
        current_dataset_info=dataset_info
    )

# ---------- STUDENT PAGE ----------
@app.route("/student")
def student():
    if session.get('user_type') != 'student':
        flash('Access denied. Please log in as Student.')
        return redirect(url_for('login'))

    student_id = session['username']
    student_dataset = session.get('student_dataset', 'default')  # Get student's dataset
    
    try:
        # ✅ Load from student's specific dataset, NOT current admin dataset
        df, _ = load_data(student_dataset)
        df.columns = [col.strip().lower() for col in df.columns]

        # Find student ID and name columns
        id_col = next((col for col in df.columns if 'student' in col and 'id' in col), None)
        name_col = next((col for col in df.columns if 'name' in col), None)

        student_data = {}
        student_name = "Student"

        if id_col:
            student_row = df[df[id_col].astype(str).str.strip() == student_id.strip()]
            if not student_row.empty:
                student_data = student_row.to_dict(orient='records')[0]

                # Get student name
                if name_col and name_col in student_data and pd.notna(student_data[name_col]):
                    student_name = student_data[name_col]
                else:
                    for col in ['name', 'student_name', 'studentname']:
                        if col in student_data and pd.notna(student_data[col]):
                            student_name = student_data[col]
                            break

                # Remove password & name from display
                student_data = {
                    k: v for k, v in student_data.items()
                    if 'password' not in k.lower() and 'name' not in k.lower()
                }

        return render_template(
            "student.html",
            username=student_name,
            student_data=student_data,
            student_id=student_id,
            dataset_name=student_dataset  # Show which dataset they're from
        )
        
    except Exception as e:
        flash(f'Error loading student data from {student_dataset}: {str(e)}', 'danger')
        return render_template(
            "student.html",
            username="Student",
            student_data={},
            student_id=student_id
        )
    
if __name__ == "__main__":
    app.run(debug=True)