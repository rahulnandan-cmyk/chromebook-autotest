""" Boot Performance test module """
import allure

@allure.feature("boot_perf")
class TestBootPerformance:
    """Boot Perf test"""
    
    def setup_class(cls):
        """ Setup Class for Boot Perf"""
        pass

    def setup_method(self, method_name):
        """ Setup Method for Boot Perf"""
        pass

    def teardown_method(self, method_name):
        """ Teardown Method for Bood Perf"""
        pass

    def teardown_class(cls):
        """ Teardown Class for Bood Perf"""
        pass

    #@allure.feature()
    def test_listing_files(self):
        """
        1. Reboot the device.
        2. Measure the boot time:

        <Repeat all the steps for 3 times>
        """
        for i in range(1,4):
            with allure.step(f"Iteration #{i}"):
                with allure.step("Listing Files"):
                    out = Data.device.send_command_expect("ls")
                    assert out, "Fail: Unable to list the files"
    
    #@allure.feature()
    def test_s5_state_power_action_shutdown_reset(self):
        """
        1. Reboot the device.
        2. Measure the boot time:

        <Repeat all the steps for 3 times>
        """
        for i in range(1,4):
            with allure.step(f"Iteration #{i}"):
                with allure.step("Reboot the device"):
                    pass
                with allure.step("Check boot time"):
                    pass
     
    #@allure.feature()
    def test_s5_state_cold_boot_time(self):
        """
        1. Ensure the device is powered OFF
        2. Power ON the device using power button
        3. Measure the boot time

        <Repeat all the steps for 3 times>
        """
        for i in range(1,4):
            with allure.step(f"Iteration #{i}"):
                with allure.step("Device Power OFF"):
                    pass
                with allure.step("Device Power ON using power button"):
                    pass
                with allure.step("Check boot time"):
                    pass
    
    #@allure.feature()
    def test_s4_state_power_action_hibernate(self):
        """
        1. Hibernate the device 
        2. Press any key and measure the time until the screen turns ON
        """
        with allure.step("Hibernate the device"):
             pass
        with allure.step("Screen wake up time"):
             pass

    #@allure.feature()
    def test_s1_s3_states_power_action_sleep(self):
        """
        1. Close the laptop lid and wait for 10 seconds
        2. Open the lid and measure the time until the screen turns ON
        """
        with allure.step("Close the laptop lid and wait for 10 seconds"):
            pass
        with allure.step("Screen turn ON time after opening the lid"):
            pass
             
    
    #@allure.feature()
    def test_boot_time_full_load_multiple_extensions_installed(self):
        """
        1. Install 10+ chrome extensions
        2. Power OFF chromebook
        3. Power ON and measure the boot time
        """
        with allure.step("Install 10+ chrome extensions"):
            pass
        with allure.step("Power OFF chromebook"):
            pass
        with allure.step("Power ON and check boot time"):
            pass
             
    #@allure.feature()
    def test_boot_time_low_battery_less_than_5_percent(self):
        """
        1. Drain the battery to below 5%
        2. Power OFF the device
        3. Power ON and measure the boot time
        """
        with allure.step("Drain the battery to below 5%"):
            pass
        with allure.step("Power OFF the device"):
            pass
        with allure.step("Power ON and measure the boot time"):
            pass

    #@allure.feature()
    def test_boot_time_after_system_update(self):
        """
        1. Update the Chromebook to the latest version.
        2. Restart and measure the boot time
        """
        with allure.step("Chromebook update to latest version"):
            pass
        with allure.step("Restart and check boot time"):
            pass

    #@allure.feature()
    def test_safe_mode_boot_performance(self):
        """
        1. Power ON the device
        2. Press Esc + Refresh + Power to enter Recovery Mode
        3. Measure the time to reach recovery screen
        """
        with allure.step("Power ON the device"):
            pass
        with allure.step("Press Esc + Refresh + Power to enter Recovery Mode"):
            pass
        with allure.step("Measure the time to reach recovery screen"):
            pass

    #@allure.feature()
    def test_boot_time_high_storage_usage(self):
        """
        1. Fill up 90% of internal storage
        2. Restart and measure the boot time  
        """
        with allure.step("Fill up 90% of internal storage"):
            pass
        with allure.step("Restart and measure the boot time"):
            pass
      
      
      
      
      
      
      
      
      
                 
    
         
                
    
