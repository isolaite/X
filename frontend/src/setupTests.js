import '@testing-library/jest-dom'

// Provide a minimal window.addUserMessage stub to avoid errors
window.addUserMessage = window.addUserMessage || (async (msg, type) => {})
