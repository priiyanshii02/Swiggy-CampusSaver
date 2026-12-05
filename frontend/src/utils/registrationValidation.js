export function validateRegistration({ full_name, email, phone, password, confirmPassword }) {
  if (String(full_name || "").trim().length < 2) return "Enter your full name (at least 2 characters).";
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(String(email || "").trim())) return "Enter a valid email address.";
  if (phone && !/^\d{7,15}$/.test(phone.trim())) return "Phone number must contain 7 to 15 digits.";
  if (password.length < 8 || password.length > 128) return "Password must be between 8 and 128 characters.";
  if (!/[A-Z]/.test(password) || !/[a-z]/.test(password) || !/\d/.test(password)) {
    return "Password must include an uppercase letter, a lowercase letter, and a digit.";
  }
  if (password !== confirmPassword) return "Passwords do not match.";
  return "";
}

export const studentRegistrationPayload = ({ full_name, email, phone, password }) => ({
  full_name,
  email,
  phone: phone || null,
  password,
});
