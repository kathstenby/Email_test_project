==============================================================================
EMAIL TEST PROJECT - GETTING STARTED AND TESTING ASSUMPTIONS
==============================================================================


1. HOW TO RUN
------------------------------------------------------------------------------
1.1  Supported platforms: Windows and macOS, with Python 3.14 or later.

1.2  Unzip the project into your Documents folder, so that it is at:

       Windows: C:\Users\<your user>\Documents\Email_test_project
       macOS  : /Users/<your user>/Documents/Email_test_project

     The scripts find this folder automatically (project_paths.py); no user
     name is written into the code. To check which folder will be used, run:

       Windows: python project_paths.py
       macOS  : python3 project_paths.py

1.3  Run all the tests with one command, from the project folder:

       Windows: python test_all.py
       macOS  : python3 test_all.py

     test_all.py shows which project folder it is using, then:
       1. clears all previously delivered emails  (clear_all_data.py)
       2. delivers the test emails                (backEndApp.py)
       3. runs the Req_159 delivery tests         (testCases_emailDelivery.py)
       4. moves spam into the spam folders        (backEndApp_check_Spam.py)
       5. runs the Req_42 spam tests              (testCases_spamCheck.py)

1.4  Results are written to the project folder, one file per requirement,
     both with the same date and time (24-hour US Mountain time), e.g.:

       test_Results_Req_159_2026_12_10_09hr_13min.txt
       test_Results_Req_42_user_identified_spam_2026_12_10_09hr_13min.txt

     Each file lists every test case as PASS or FAIL and ends with a summary
     and an OVERALL RESULT.

1.5  Test data is already included; you do not need to add any. However, to add a
     test case, copy another .eml file into:

       Documents/Email_test_project/inputTestEmailFiles

     It is picked up and tested automatically on the next run.

1.6  A user is identified by their name and email address in the form
     Kath Stenby <kath@example.com>: the user is "Kath Stenby" and their
     email address is kath@example.com. Each user's mail is delivered to a
     folder with their name in Documents/Email_test_project/inputUserFolder.

1.7  For full details of the data setup, flow and every test case, see:
       Testing_Doc_Req_159.txt   (email delivery)
       Testing_Doc_Req_42.txt    (user identified spam)


2. ASSUMPTIONS (OUT OF SCOPE)
------------------------------------------------------------------------------
The following are assumed to be handled elsewhere and are not tested:

2.1  Virus, phishing and malware scanning. The test data is assumed to have
     passed through a secure email gateway or open source scanner, such as:
       - Cloud services: Proofpoint, Mimecast, Barracuda Email Protection,
         Cisco Secure Email, Microsoft Defender for Office 365.
       - Self-hosted or open source: Proxmox Mail Gateway, MailScanner,
         SpamAssassin with ClamAV (antivirus).

2.2  Reverse DNS lookup, which is done by the inbound mail server.

2.3  Bounced emails for users who no longer exist.

2.4  Load testing.

2.5  Network outage testing.


3. TEST DATA SUMMARY
------------------------------------------------------------------------------
3.1  Test data is in Documents/Email_test_project/inputTestEmailFiles as
     plain text .eml files, with To, Cc and/or Bcc lines covering delivery
     to the correct users.

3.2  German and Japanese language emails are included.

3.3  Special characters in names and email addresses are included.

3.4  Spam emails (from the domain spamEmail.com) are included.

3.5  If the test data folder is missing or has no .eml files, the scripts
     stop with: "ERROR: Test data is not properly set".


4. OVERVIEW OF THE TEST SCRIPTS
------------------------------------------------------------------------------
Req_159: Email shall be sent to any valid email address in the To, Cc
         and/or Bcc lines.
         Test script: testCases_emailDelivery.py

  1.  Every To, Cc and Bcc recipient receives the email in their own user
      folder, for single and multiple recipients on each line.
  2.  To and Cc recipients' copies show no Bcc line.
  3.  Each Bcc recipient's copy shows only their own Bcc address, never the
      other Bcc recipients (tested with single, multiple and 50 Bcc
      recipients).
  4.  Reverse testing: no one other than the listed recipients receives
      the email, and no one other than the Bcc recipients receives a Bcc
      copy.
  5.  The From line is at the top of every delivered email.
  6.  From, To, Cc, Subject and the message body and attachments are
      unchanged by delivery.
  7.  Names and addresses with special characters are delivered correctly.
  8.  German and Japanese names, subjects and message text are delivered
      correctly.
  9.  Every user has a spam folder, and it is empty after delivery.
  10. Running the delivery again does not create duplicate emails.


Req_42:  All email identified as spam by the user shall automatically be
         moved to the spam folder.
         Test script: testCases_spamCheck.py

  1.  Spam is identified (simulating the user marking it as spam) by the
      sender's domain, spamEmail.com, in any letter case.
  2.  backEndApp_check_Spam.py moves each spam email from the user's folder
      into that user's spam folder, for To, Cc and Bcc recipients.
  3.  No spam email remains in the user's folder, and the moved email is
      unchanged.
  4.  Non-spam email stays in the user's folder and is not moved.
  5.  Reverse testing: each spam folder holds only that user's spam.
  6.  If the same spam email is received more than once, only one copy is
      kept in the spam folder.
==============================================================================
