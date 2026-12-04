/**
 * MCCodes Version 2.0.5b
 * Copyright (C) 2005-2012 Dabomstew
 *
 * Released under the MIT License by the copyright holders; see LICENSE.
 * (This replaces the pre-MIT licence notice the file used to carry.)
 *
 * File: js/register.js
 */

/**
 * Functions for Register Page (mostly just simple AJAX calls)
 */

const doCheck = (opts) => {
    const fd = new FormData();
    fd.set(opts.key, encodeURIComponent(opts.value));
    fetch(opts.location, {
        method: "post",
        body: fd
    }).then(r => r.json()).then(response => {
        document.getElementById(opts.responseElem).innerHTML = response;
    }).catch(err => console.error(err));
}
const CheckPasswords = (password) => {
    doCheck({
        location: "check.php",
        key: "password",
        value: password,
        responseElem: "passwordresult"
    });
}

const CheckUsername = (name) => {
    doCheck({
        location: "checkun.php",
        key: "username",
        value: name,
        responseElem: "usernameresult"
    });
}

function CheckEmail(email) {
    doCheck({
        location: "checkem.php",
        key: "email",
        value: email,
        responseElem: "emailresult"
    });
}

const PasswordMatch = () => {
    const pwt1 = document.getElementById("pw1").value;
    const pwt2 = document.getElementById("pw2").value;
    const resultElem = document.getElementById("cpasswordresult");
    resultElem.innerHTML = (pwt1.length > 0 && pwt1 === pwt2) ? `<span style="color: #008800;">OK</span>` : `<span style="color: #FF0000;">Not Matching</span>`;
}
