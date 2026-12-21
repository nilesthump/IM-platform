(() => {
    const title = document.createElement('strong');
    title.textContent = 'Echo';
    document.getElementById('view').append(title, '  ·  /echo Hello → Echo: Hello');
})();
