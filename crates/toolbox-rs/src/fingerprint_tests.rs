use super::*;

#[test]
fn nginx_jquery_fixture() {
    let h = vec![("Server".to_string(), "nginx/1.18.0".to_string())];
    let body = r#"<script src="/static/jquery-3.3.1.min.js"></script>"#;
    let found = detect(&h, body);
    assert_eq!(found["nginx"], "1.18.0");
    assert_eq!(found["jquery"], "3.3.1");
    let r = report(&found);
    let cves: Vec<&str> = r["findings"].as_array().unwrap().iter().map(|f| f["cve"].as_str().unwrap()).collect();
    assert!(cves.contains(&"CVE-2021-23017"));
    assert!(cves.contains(&"CVE-2020-11022"));
    assert!(!cves.contains(&"CVE-2023-44487x"));
    assert_eq!(r["findings"][0]["remediation"], "upgrade jquery to >= 3.5.0");
}
