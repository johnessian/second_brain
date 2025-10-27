import React, { useState } from 'react';

const modalOverlayStyle = {
    position: 'fixed',
    top: 0,
    left: 0,
    right: 0,
    bottom: 0,
    backgroundColor: 'rgba(0, 0, 0, 0.5)',
    display: 'flex',
    justifyContent: 'center',
    alignItems: 'center',
    zIndex: 1000,
};

const modalContentStyle = {
    backgroundColor: '#fff',
    padding: '30px',
    borderRadius: '8px',
    boxShadow: '0 4px 6px rgba(0, 0, 0, 0.1)',
    maxWidth: '500px',
    width: '90%',
};

const modalHeaderStyle = {
    fontSize: '20px',
    fontWeight: 'bold',
    marginBottom: '20px',
    color: '#333',
};

const formGroupStyle = {
    marginBottom: '20px',
};

const labelStyle = {
    display: 'block',
    marginBottom: '8px',
    fontWeight: '500',
    color: '#555',
};

const inputStyle = {
    width: '100%',
    padding: '10px',
    fontSize: '14px',
    border: '1px solid #ccc',
    borderRadius: '4px',
    boxSizing: 'border-box',
};

const inputErrorStyle = {
    ...inputStyle,
    borderColor: '#dc3545',
};

const hintStyle = {
    fontSize: '12px',
    color: '#888',
    marginTop: '4px',
};

const errorStyle = {
    fontSize: '12px',
    color: '#dc3545',
    marginTop: '4px',
};

const buttonContainerStyle = {
    display: 'flex',
    justifyContent: 'flex-end',
    gap: '10px',
    marginTop: '24px',
};

const buttonStyle = {
    padding: '10px 20px',
    borderRadius: '4px',
    border: 'none',
    fontSize: '14px',
    fontWeight: '500',
    cursor: 'pointer',
    transition: 'background-color 0.2s',
};

const cancelButtonStyle = {
    ...buttonStyle,
    backgroundColor: '#6c757d',
    color: 'white',
};

const submitButtonStyle = {
    ...buttonStyle,
    backgroundColor: '#007bff',
    color: 'white',
};

const submitButtonDisabledStyle = {
    ...submitButtonStyle,
    backgroundColor: '#ccc',
    cursor: 'not-allowed',
};

function DateTimeModal({ isOpen, onClose, onSubmit, initialDate, initialTime, isLoading }) {
    const [date, setDate] = useState(initialDate || '');
    const [time, setTime] = useState(initialTime || '');
    const [errors, setErrors] = useState({ date: '', time: '' });

    const validateDate = (dateStr) => {
        if (!dateStr) return 'Date is required';

        // Check format YYYY-MM-DD
        const dateRegex = /^\d{4}-\d{2}-\d{2}$/;
        if (!dateRegex.test(dateStr)) {
            return 'Format must be YYYY-MM-DD';
        }

        // Check if valid date
        const [year, month, day] = dateStr.split('-').map(Number);
        const dateObj = new Date(year, month - 1, day);
        if (
            dateObj.getFullYear() !== year ||
            dateObj.getMonth() !== month - 1 ||
            dateObj.getDate() !== day
        ) {
            return 'Invalid date';
        }

        return '';
    };

    const validateTime = (timeStr) => {
        if (!timeStr) return 'Time is required';

        // Check format HH:MM
        const timeRegex = /^\d{2}:\d{2}$/;
        if (!timeRegex.test(timeStr)) {
            return 'Format must be HH:MM';
        }

        // Check if valid time
        const [hours, minutes] = timeStr.split(':').map(Number);
        if (hours < 0 || hours > 23 || minutes < 0 || minutes > 59) {
            return 'Invalid time';
        }

        return '';
    };

    const handleDateChange = (e) => {
        const value = e.target.value;
        setDate(value);
        setErrors(prev => ({ ...prev, date: '' }));
    };

    const handleTimeChange = (e) => {
        const value = e.target.value;
        setTime(value);
        setErrors(prev => ({ ...prev, time: '' }));
    };

    const handleSubmit = () => {
        // Validate inputs
        const dateError = validateDate(date);
        const timeError = validateTime(time);

        if (dateError || timeError) {
            setErrors({ date: dateError, time: timeError });
            return;
        }

        // Call the onSubmit callback with validated values
        onSubmit({ date, time });
    };

    const handleCancel = () => {
        // Reset form
        setDate(initialDate || '');
        setTime(initialTime || '');
        setErrors({ date: '', time: '' });
        onClose();
    };

    if (!isOpen) return null;

    return (
        <div style={modalOverlayStyle} onClick={handleCancel}>
            <div style={modalContentStyle} onClick={(e) => e.stopPropagation()}>
                <h2 style={modalHeaderStyle}>Save to Google Drive</h2>

                <div style={formGroupStyle}>
                    <label style={labelStyle}>Date</label>
                    <input
                        type="text"
                        value={date}
                        onChange={handleDateChange}
                        placeholder="YYYY-MM-DD"
                        style={errors.date ? inputErrorStyle : inputStyle}
                        disabled={isLoading}
                    />
                    {errors.date ? (
                        <div style={errorStyle}>{errors.date}</div>
                    ) : (
                        <div style={hintStyle}>Format: YYYY-MM-DD (e.g., 2025-10-27)</div>
                    )}
                </div>

                <div style={formGroupStyle}>
                    <label style={labelStyle}>Time</label>
                    <input
                        type="text"
                        value={time}
                        onChange={handleTimeChange}
                        placeholder="HH:MM"
                        style={errors.time ? inputErrorStyle : inputStyle}
                        disabled={isLoading}
                    />
                    {errors.time ? (
                        <div style={errorStyle}>{errors.time}</div>
                    ) : (
                        <div style={hintStyle}>Format: HH:MM (e.g., 14:30)</div>
                    )}
                </div>

                <div style={buttonContainerStyle}>
                    <button
                        onClick={handleCancel}
                        style={cancelButtonStyle}
                        disabled={isLoading}
                    >
                        Cancel
                    </button>
                    <button
                        onClick={handleSubmit}
                        style={isLoading ? submitButtonDisabledStyle : submitButtonStyle}
                        disabled={isLoading}
                    >
                        {isLoading ? 'Saving...' : 'Save to Google Drive'}
                    </button>
                </div>
            </div>
        </div>
    );
}

export default DateTimeModal;
