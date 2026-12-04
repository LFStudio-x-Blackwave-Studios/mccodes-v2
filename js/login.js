/**
 * MCCodes Version 2.0.5b
 * Copyright (C) 2005-2012 Dabomstew
 *
 * Released under the MIT License by the copyright holders; see LICENSE.
 * (This replaces the pre-MIT licence notice the file used to carry.)
 *
 * File: js/login.js
 */
const getCookieVal = (offset) => {
    let endstr = document.cookie.indexOf(";", offset);
    if (endstr === -1) {
        endstr = document.cookie.length;
    }
    return decodeURIComponent(document.cookie.substring(offset, endstr));
}

const GetCookie = (name) => {
    const arg = name + "=";
    const alen = arg.length;
    const clen = document.cookie.length;
    let i = 0;
    while (i < clen) {
        const j = i + alen;
        if (document.cookie.substring(i, j) === arg) {
            return getCookieVal(j);
        }
        i = document.cookie.indexOf(" ", i) + 1;
        if (i === 0) {
            break;
        }
    }
    return null;
}

const SetCookie = (name, value, expires, path = null, domain = null, secure = null) => {
    document.cookie = name + "=" + encodeURIComponent(value) + ((expires) ? "; expires=" + expires.toDateString() : "") + ((path) ? "; path=" + path : "") + ((domain) ? "; domain=" + domain : "") + ((secure) ? "; secure" : "");
}

const DeleteCookie = (name, path, domain) => {
    if (GetCookie(name)) {
        document.cookie = name + "=" + ((path) ? "; path=" + path : "") + ((domain) ? "; domain=" + domain : "") + "; expires=Thu, 01-Jan-70 00:00:01 GMT";
    }
}

let usr;
let pw;
let sv;

const getme = () => {
    usr = document.login.username;
    pw = document.login.password;
    sv = document.login.save;

    // Only the username is remembered. Clear the password cookie that older versions saved.
    DeleteCookie('password');
    if (GetCookie('username') != null) {
        usr.value = GetCookie('username');
    }
    if (GetCookie('save') === 'true') {
        sv[0].checked = true;
    } else {
        sv[1].checked = true;
    }

}

const saveme = () => {
    if (usr.value.length > 0 && pw.value.length > 0) {
        if (sv[0].checked) {
            let expdate = new Date();
            expdate.setTime(expdate.getTime() + 31536000000);
            SetCookie('username', usr.value, expdate);
            SetCookie('save', 'true', expdate);
        }
        if (sv[1].checked) {
            DeleteCookie('username');
            DeleteCookie('save');
        }
    } else {
        alert('You must enter a username/password.');
        return false;
    }
}
